#!/usr/bin/env node
// Necessity-based chain discovery.
//
// The original discover-chains.js stops as soon as a recorded sink flow
// mentions any property name in the injected set. That is a name-to-sink
// association: a page whose properties each reach unrelated operations, plus
// one property that happens to reach a sink, satisfies it just as well as a
// page where each property gates the next.
//
// This task replaces that criterion with an experimental one. For every
// property in the candidate set it removes that one anchor, re-runs the page,
// and compares the recorded sink flow against the full-set baseline. A
// property is *necessary* when its removal makes the flow disappear. The
// necessary set is then the chain: properties that must all be present for the
// sink to be reached, ordered by the instrumented source location of each read.
//
// Necessity is stronger than association but still not a proof of control-flow
// gating. Removing an anchor can also change a value read by an unrelated
// operation. The report therefore records both the necessity result and the
// observed read order, and leaves the gating claim to inspection.
//
// Env:
//   HULK_RUN_ID, HULK_OUTPUT_DIR, HULK_WORKSPACE, HULK_SITE_URL,
//   HULK_BROWSER_CONFIG, HULK_CANDIDATE_HREF, HULK_MAX_TARGETS
//   HULK_MAX_ABLATIONS  cap on removal runs (default 12)

const fs = require("fs").promises;
const path = require("path");
const { fileURLToPath } = require("url");
const { spawnSync } = require("child_process");

const taskDir = __dirname;
const hulkDir = path.resolve(taskDir, "../..");
const crawlerSrcDir = path.join(hulkDir, "crawler", "src");
const runId = process.env.HULK_RUN_ID;
const outputDir = process.env.HULK_OUTPUT_DIR;
const workspaceRoot = process.env.HULK_WORKSPACE;
const templatePath = path.join(taskDir, "config.scheduler.template.yml");
const browserConfigPath = process.env.HULK_BROWSER_CONFIG;
const maxTargets = Number(process.env.HULK_MAX_TARGETS || 12);
const maxAblations = Number(process.env.HULK_MAX_ABLATIONS || 12);
const baseUrl = new URL(process.env.HULK_SITE_URL);
const candidateHref = process.env.HULK_CANDIDATE_HREF || baseUrl.href;
const identifier = /^[A-Za-z_$][\w$]*$/;

// Filled in by main() before any round runs; see propertyReads.
let pageSource = null;

/**
 * Names the page already supplies in its own markup.
 *
 * A fixture that ships a clobbering payload defines its own shape for a name —
 * two `<form id="APP_CONFIG">` elements making an HTMLCollection, a named form
 * exposing a control, and so on. Injecting a plain anchor for the same name
 * would displace that shape, and since the injected markup is inserted before
 * the fixture's payload it wins. The scanner would then be ablating its own
 * markup rather than measuring the fixture's chain.
 *
 * Only the region ahead of the first executable `<script>` counts, because that
 * is the region the payload occupies and the region the injection targets.
 */
function namesSuppliedByPage(source) {
  if (!source) return new Set();

  const code = source.replace(/<!--[\s\S]*?-->/g, " ");
  const firstScript = /<script\b/i.exec(code);
  const head = firstScript ? code.slice(0, firstScript.index) : code;

  // A name the page supplies in its own markup is already clobberable, so
  // injecting a carrier for it would *displace* the fixture's shape: the
  // injected markup lands ahead of the payload, and two same-named elements
  // turn a single-element named access into an HTMLCollection. chain_02/09/10
  // supply `currentScript` as `<img name="currentScript">` (a `name`, not an
  // `id`); collecting only `id` let the scanner inject a second carrier, the
  // document's named collection resolved to a 2-element collection, and the
  // page's `.src` / `.dataset` read failed (the seeded full-set regression).
  // Both attributes are therefore collected.
  const supplied = new Set();
  const pattern = /\b(?:id|name)\s*=\s*["']([^"']+)["']/gi;
  let match;
  while ((match = pattern.exec(head)) !== null) {
    supplied.add(match[1]);
  }
  return supplied;
}

/**
 * Every identifier the page reads as a clobberable global, extracted from
 * source.
 *
 * This is the candidate seed for payload-free pages: a page whose defaults are
 * object literals records no window-property source at baseline, so the only
 * way to know which names to inject is to read them off the source.
 *
 * Two forms are recognised:
 *   - `window.X` (and `window.X.y...`) — X is the clobberable global.
 *   - a bare `X.prop` read where X is not a known host object. These cover
 *     pages that reach a clobbered global without the `window.` prefix.
 *
 * The host objects (`window`, `document`, `console`, `location`, `Math`,
 * `JSON`, ...) are excluded: they are always defined, so injecting a shape for
 * them is meaningless and they would otherwise dominate the candidate set.
 * Comments are stripped first so prose does not seed candidates.
 */
const HOST_OBJECTS = new Set([
  "window", "document", "console", "location", "navigator", "history",
  "localStorage", "sessionStorage", "indexedDB", "Math", "JSON", "Object",
  "Array", "String", "Number", "Boolean", "Date", "RegExp", "Function",
  "Promise", "Symbol", "Map", "Set", "WeakMap", "WeakSet", "Proxy", "Reflect",
  "parseInt", "parseFloat", "isNaN", "isFinite", "encodeURIComponent",
  "decodeURIComponent", "globalThis", "self", "top", "parent", "frames"
]);

function sourceReadNames(source) {
  if (!source) return [];
  const code = source.replace(/<!--[\s\S]*?-->/g, " ");
  const windowed = new Set();
  const bare = new Set();
  // `window.X` and `window.X.y...` — an explicit global reference.
  const windowedPattern = /\bwindow\s*\.\s*([A-Za-z_$][\w$]*)/g;
  let match;
  while ((match = windowedPattern.exec(code)) !== null) windowed.add(match[1]);
  // Bare dotted reads `X.y` / `X.y.z` where X is an identifier. These cover
  // pages that reach a clobbered global without the `window.` prefix.
  const barePattern = /\b([A-Za-z_$][\w$]*)\s*\.\s*[A-Za-z_$][\w$]*/g;
  while ((match = barePattern.exec(code)) !== null) {
    if (!HOST_OBJECTS.has(match[1])) bare.add(match[1]);
  }
  // Exclude locally declared names from the *bare* reads. A `var/let/const X`
  // binding shadows any global X, so a bare `X.y` read is a read on the local,
  // not on a clobberable global. Without this filter the candidate set fills
  // with locals (chain_02's `document_obj`, `scripts`, `chunkIds`, `config`,
  // `script`, `scriptUrl`), and injecting a shape for a local displaces the
  // fixture's own payload — the seeded control then loses its baseline flow
  // (chain_02 no-chain -> no-flow).
  //
  // The exclusion applies only to bare reads: `window.X` reaches the global
  // even when a local X exists, and a local assigned from a global
  // (`var config = window.WEBPACK_CONFIG`) is covered by the windowed pass
  // plus propertyReads' alias pass, which attributes `config.hotReload` back
  // to WEBPACK_CONFIG.
  const locals = new Set();
  const decl = /\b(?:var|let|const)\s+([A-Za-z_$][\w$]*)/g;
  while ((match = decl.exec(code)) !== null) locals.add(match[1]);
  const names = new Set(windowed);
  for (const name of bare) {
    if (!locals.has(name)) names.add(name);
  }
  return [...names].filter(name => !HOST_OBJECTS.has(name));
}

/**
 * Fetch the fixture's own source, from disk when it is a file: URL and over
 * HTTP otherwise. Returns null when neither works, which disables read probing
 * rather than failing the whole scan.
 */
async function fetchPageSource() {
  if (baseUrl.protocol === "file:") {
    try {
      return await fs.readFile(fileURLToPath(baseUrl.href), "utf8");
    } catch {
      return null;
    }
  }
  try {
    const response = await fetch(baseUrl.href);
    return response.ok ? await response.text() : null;
  } catch {
    return null;
  }
}

async function findFiles(root, basename, found = []) {
  let entries;
  try { entries = await fs.readdir(root, { withFileTypes: true }); }
  catch { return found; }
  for (const entry of entries) {
    const file = path.join(root, entry.name);
    if (entry.isDirectory()) await findFiles(file, basename, found);
    else if (entry.name === basename) found.push(file);
  }
  return found;
}

function escapeAttribute(value) {
  return String(value).replace(/&/g, "&amp;").replace(/"/g, "&quot;").replace(/</g, "&lt;");
}

function anchorFor(name) {
  return `<a id="${escapeAttribute(name)}" name="${escapeAttribute(name)}" href="${escapeAttribute(candidateHref)}">${escapeAttribute(name)}</a>`;
}

function markupFor(names, readInfo) {
  const info = readInfo || propertyReads(pageSource, [...names]);
  return [...names].map(name => candidateFor(name, info)).join("\n");
}

/**
 * Shape-selecting candidate grammar.
 *
 * The anchor-only grammar fails on two read shapes the fixtures use:
 *
 *   1. `a.b` where `b` is not a reflected IDL attribute of `A` (e.g.
 *      `APP_CONFIG.debug`, `SETTINGS.check`). A *single* `<form id="a">`
 *      exposes its named child control as `a.b`, and the control's `value`
 *      attribute is a string — so the read yields a tainted string instead of
 *      `undefined`.
 *   2. `a.b.c` (e.g. `UMEDITOR_CONFIG.plugins.autoload`). Two same-id
 *      `<form id="a">` elements make `a` an HTMLCollection whose named access
 *      returns the form named `b`; that form's named control then supplies
 *      `a.b.c`. Collection named access cannot see controls nested inside a
 *      form, which is why the two-form shape is required here.
 *
 * The shape for each name is chosen from the dotted chains the page source
 * actually reads on it (see `propertyReads`). Names with no observed reads
 * keep the anchor: they serve as truthiness gates, where any element works.
 * A name whose reads are all satisfiable by the anchor's reflected IDL
 * attributes (`href`, `id`, `name`, ...) also keeps the anchor.
 */
const ANCHOR_REFLECTED_PROPS = new Set([
  "href", "id", "name", "target", "type", "rel", "title", "download", "coords",
  "shape", "rev", "media", "hreflang", "ping", "text", "textContent",
  "dataset", "childNodes", "children", "firstChild", "lastChild", "length",
  "parentNode", "parentElement", "nextSibling", "previousSibling",
  // data-* carriers: any data-foo read is answered by data-foo="..." on the
  // anchor, and the DOMStringMap it yields is taintable (createTaintValue
  // special-cases DOMStringMap).
  "data-code", "data-factory", "data-html"
]);

// A read whose leaf is a reflected IDL attribute (href, protocol, dataset, ...)
// is satisfied by the anchor shape even at depth: the anchor's own properties
// answer it. Only reads through *named* shapes need a form.
function leafIsReflected(chain) {
  const leaf = chain.split(".").pop();
  return ANCHOR_REFLECTED_PROPS.has(leaf) || leaf.startsWith("data-");
}

// A two-level read `name.mid.leaf` is satisfied by the anchor when the leaf is
// a reflected attribute: the anchor's `name` attribute makes it reachable as
// `name.mid` (named access on the window's collection of named elements), and
// the anchor's reflected `mid` answers the leaf. chain_01's
// `debugEndpoint.protocol` is exactly this shape — the fixture's own payload
// uses two same-named anchors for it.
function anchorSatisfiesTwoLevel(chain) {
  const segments = chain.split(".");
  if (segments.length !== 3) return false;
  return leafIsReflected(chain);
}

// data-* carrier: one element per read chain, each carrying its leaf as a
// data-* attribute. Used for reads the anchor cannot answer because the leaf
// is not a reflected attribute of <a> (e.g. `dataset.code`, `dataset.factory`).
// The element also serves as a truthiness gate.
function dataCarrierFor(name, chains) {
  return chains.map(chain => {
    const leaf = chain.split(".").pop();
    const attr = leaf.startsWith("data-") ? leaf : `data-${leaf}`;
    return `<i id="${escapeAttribute(name)}" ${attr}="${escapeAttribute(candidateHref)}"></i>`;
  }).join("\n");
}

// A name whose reads are rooted at `document` needs a non-anchor shape. The
// read chains are attributed to the candidate name by propertyReads, which
// strips the `document.` root, so the root has to be recovered from the source.
//
// `documentRootedNames` returns every name the page reads through `document`
// — directly (`document.X`) or through an alias bound to the document object
// (`var doc = document; doc.X`). Those are the clobberable primitives an
// `<img name=...>` (or, for a typed collection, a same-typed element) answers:
// the document's named collection is what resolves them, not a window global,
// so an anchor's `name` attribute never reaches them and the anchor/form shapes
// cannot satisfy the read.
//
// Cached: the page source is fixed for the whole scan.
let documentRootedCache = null;
function documentRootedNames(source) {
  if (documentRootedCache && source === documentRootedCache.source) {
    return documentRootedCache.names;
  }
  const names = new Set();
  if (source) {
    const code = source.replace(/<!--[\s\S]*?-->/g, " ");
    // `var doc = document` binds an alias to the document object itself.
    const docAliases = new Set();
    const aliasPattern = /\b(?:var|let|const)\s+([A-Za-z_$][\w$]*)\s*=\s*document\s*(?:;|\)|\|\||\n|$)/g;
    let match;
    while ((match = aliasPattern.exec(code)) !== null) docAliases.add(match[1]);
    // `document.X` and `<documentAlias>.X`.
    const readPattern = /\b([A-Za-z_$][\w$]*)\s*\.\s*([A-Za-z_$][\w$]*)/g;
    while ((match = readPattern.exec(code)) !== null) {
      const [, base, name] = match;
      if (base === "document" || docAliases.has(base)) names.add(name);
    }
  }
  documentRootedCache = { source, names };
  return names;
}

// The document-rooted names whose read is a *value* read rather than a method
// call. `document.currentScript` and `document.scripts` are properties of the
// document an element in its named collection answers; `document.createElement`
// and `document.querySelector` are IDL *methods*, and an element sharing their
// name shadows the method — `var script = document.createElement("script")`
// then throws `is not a function` and the rest of the page never runs. The
// runtime draws the same line (`isFunction(val)` in taint-sources.js), so the
// candidate seeding must too: a name read only through `document.X(...)` is not
// a clobberable value and gets no carrier.
function documentRootedValueNames(source) {
  const names = documentRootedNames(source);
  if (!source || !names.size) return names;
  const code = source.replace(/<!--[\s\S]*?-->/g, " ");
  const called = new Set();
  // Any `document.X(` / `<docAlias>.X(` occurrence marks X as a method.
  const callPattern = /\b([A-Za-z_$][\w$]*)\s*\.\s*([A-Za-z_$][\w$]*)\s*\(/g;
  let match;
  while ((match = callPattern.exec(code)) !== null) called.add(match[2]);
  return new Set([...names].filter(name => !called.has(name)));
}

function needsImgShape(name, source = pageSource) {
  return documentRootedNames(source).has(name);
}

function formFor(name, chains) {
  // One-level reads `name.prop` -> a single <form id="name"> whose named
  // controls answer `name.prop` directly.
  // Two-level reads `name.a.b` -> two same-id <form id="name"> elements, so
  // `name` is an HTMLCollection; the first form carries name="a" and the
  // control named "b", so `name.a` returns that form and `name.a.b` returns
  // the control. Collection named access cannot see controls nested inside a
  // form, which is why the two-form shape is required here.
  const oneLevel = new Set();
  const twoLevel = [];
  for (const chain of chains) {
    const segments = chain.split(".");
    if (segments.length === 2) oneLevel.add(segments[1]);
    else if (segments.length === 3) twoLevel.push([segments[1], segments[2]]);
  }

  const controls = [...oneLevel].map(prop =>
    `<input name="${escapeAttribute(prop)}" value="${escapeAttribute(candidateHref)}">`).join("");
  const nested = twoLevel.map(([mid, leaf]) =>
    `<input name="${escapeAttribute(leaf)}" value="${escapeAttribute(candidateHref)}">`).join("");

  const parts = [];
  if (oneLevel.size || !twoLevel.length) {
    parts.push(`<form id="${escapeAttribute(name)}">${controls}</form>`);
  }
  if (twoLevel.length) {
    // The first form is named with the first intermediate segment so the
    // collection's named access returns it; the second form completes the
    // collection shape (length > 1). The leaf is carried as a data-*
    // attribute on the named form: the form's own named access would be
    // shadowed by its nested control, and a data-* attribute is reflected on
    // any element.
    const firstName = twoLevel[0][0];
    const leafAttrs = twoLevel.map(([, leaf]) =>
      `data-${escapeAttribute(leaf)}="${escapeAttribute(candidateHref)}"`).join(" ");
    parts.push(`<form id="${escapeAttribute(name)}" name="${escapeAttribute(firstName)}" ${leafAttrs}>${nested}</form>`);
    parts.push(`<form id="${escapeAttribute(name)}"></form>`);
  }
  return parts.join("\n");
}

function candidateFor(name, readInfo, source = pageSource) {
  const reads = (readInfo && readInfo.reads) || {};
  const chains = (readInfo && readInfo.chains) || {};
  const props = reads[name] || [];
  const nameChains = chains[name] || props.map(prop => `${name}.${prop}`);

  // No observed reads: the name serves as a truthiness gate, where any
  // element works and the anchor is the cheapest.
  if (!props.length) return anchorFor(name);

  // Document-rooted names (`currentScript`, `scripts`) are answered by an
  // element in the document's collection, not a window global: the page reads
  // them as `document.currentScript` / `document.scripts`, and only an element
  // the document's collection resolves reaches them. The element carries `src`
  // (the URL sink value) plus a `data-*` attribute for every `dataset.*` read,
  // so `currentScript.dataset.embed` is satisfied by `data-embed`.
  //
  // One carrier vs two:
  //   - A *named-access* read (`document.currentScript`, resolved through the
  //     document's named element collection) needs a single `<img name=...>`:
  //     any element joins the named collection, so one carrier answers it.
  //   - A *collection* read (`document.scripts`, indexed as
  //     `scripts[scripts.length - 1]`) needs TWO same-named carriers. With one,
  //     the IDL `document.scripts` HTMLCollection (script elements only) wins
  //     and the page's own inline script stays the last member. With two
  //     `<img name="scripts">`, the document's *named* element collection
  //     shadows the IDL property, so `document.scripts` becomes the named
  //     HTMLCollection whose last member is the attacker img (chain_08). The
  //     fixture's own payload uses exactly this two-`<img>` shape.
  //
  // A collection read is recognised by a `.length` chain on the name (the page
  // indexes `scripts[scripts.length - 1]`); `currentScript` is never read with
  // `.length`, so it keeps the single-carrier shape.
  if (needsImgShape(name, source)) {
    const dataAttrs = nameChains
      .filter(chain => chain.split(".").includes("dataset"))
      .map(chain => {
        // `currentScript.dataset.embed` -> the leaf is `embed`; the element's
        // attribute is `data-embed`. A chain that already carries a `data-*`
        // leaf keeps it verbatim.
        const leaf = chain.split(".").pop();
        return leaf.startsWith("data-") ? leaf : `data-${leaf}`;
      });
    const uniqueAttrs = [...new Set(dataAttrs)]
      .map(attr => ` ${attr}="${escapeAttribute(candidateHref)}"`).join("");
    const carrier =
      `<img name="${escapeAttribute(name)}" src="${escapeAttribute(candidateHref)}"${uniqueAttrs}>`;
    const isCollectionRead = nameChains.some(chain =>
      chain.split(".").pop() === "length");
    return isCollectionRead ? `${carrier}\n${carrier}` : carrier;
  }

  // Split the reads into those the anchor's own reflected IDL attributes can
  // answer (possibly at any depth) and those that need a named shape.
  const named = nameChains.filter(chain => !leafIsReflected(chain) && !anchorSatisfiesTwoLevel(chain));
  if (!named.length) return anchorFor(name);

  // Only one-level and two-level chains are in the grammar; deeper reads stay
  // anchors and will surface as coverage gaps.
  const shallow = named.every(chain => chain.split(".").length <= 3);
  if (!shallow) return anchorFor(name);

  // dataset.* reads are answered by a data-* attribute on the element itself,
  // which the form shape cannot provide (a form's dataset is its own, and the
  // intermediate segment would have to be literally "dataset").
  const datasetReads = named.filter(chain => chain.split(".").includes("dataset"));
  const formReads = named.filter(chain => !chain.split(".").includes("dataset"));
  const shapes = [];
  if (datasetReads.length) shapes.push(dataCarrierFor(name, datasetReads));
  if (!formReads.length) {
    const anchorAnswered = nameChains.filter(chain => leafIsReflected(chain) || anchorSatisfiesTwoLevel(chain));
    if (anchorAnswered.length) shapes.push(anchorFor(name));
    return shapes.join("\n");
  }

  // Mixed reads: the anchor answers the reflected and two-level-reflected
  // ones, and the form answers the named ones. Emit both shapes.
  const anchorAnswered = nameChains.filter(chain => leafIsReflected(chain) || anchorSatisfiesTwoLevel(chain));
  const form = formFor(name, formReads);
  if (anchorAnswered.length) shapes.push(anchorFor(name));
  shapes.push(form);
  return shapes.join("\n");
}

/**
 * Extract the properties the page reads on each candidate name.
 *
 * The runtime records a taint source for `window.stageC` but not for the
 * `.path` read that follows it: `defaultGetFieldModel` only propagates when the
 * base is tainted, and a read yielding `undefined` produces no taint at all
 * because createTaintValue returns undefined and null unchanged. So the source
 * inventory alone cannot say which reads the candidate grammar actually
 * satisfies. Reading the source text can.
 *
 * Both `stageC.path` and `window.stageC.path` are recognised, since a page may
 * reach a clobbered global through either form.
 *
 * Returns `{reads, chains}`: `reads[name]` lists the directly observed
 * properties, and `chains[name]` lists the full dotted chains rooted at `name`
 * (`stageC.path`, `stageC.href`, ...). The shape selector needs the chains,
 * because the read *depth* decides the element shape: a one-level read `a.b`
 * is satisfied by a single `<form id="a">` with a control named `b`, while a
 * two-level read `a.b.c` needs the two-form collection shape.
 *
 * Reads through an alias (`var cfg = window.X; cfg.plugins`) are attributed
 * back to `X` by a first-pass alias scan, because the fixtures read their
 * clobbered globals exclusively through locals. The alias scan only recognises
 * direct `var/let/const x = window.X` bindings, not transitive ones.
 */
function propertyReads(source, names) {
  const reads = Object.fromEntries(names.map(name => [name, new Set()]));
  const chains = Object.fromEntries(names.map(name => [name, new Set()]));
  if (!source) return { reads, chains };

  // Strip comments so a read documented in prose is not mistaken for code.
  const code = source.replace(/<!--[\s\S]*?-->/g, " ");

  // Pass 1: alias tracking. `var cfg = window.X || {...}` and
  // `var cfg = window.X` both bind the candidate name to a local alias, and
  // every later `cfg.a.b` read is really a read on X. Without this pass the
  // fixture's own reads are invisible: chain_07 reads UMEDITOR_CONFIG only
  // through `cfg`, so the shape selector would see no reads and inject an
  // anchor that cannot answer `cfg.plugins.autoload`.
  //
  // Two alias forms are recognised:
  //   - `var x = window.X` (and `|| default`) — the candidate is a window
  //     global reached through a local.
  //   - `var x = document.X` (and `|| default`, and `var x = doc.X` where
  //     `doc` is itself `var doc = document`) — the candidate is a
  //     document-rooted name (`currentScript`, `scripts`). chain_08 reads
  //     `document.scripts` only through `var scripts = doc.scripts`, so
  //     without this form the `scripts.length` read is invisible and the
  //     shape selector cannot tell the read needs an <img> collection.
  const aliases = new Map(); // alias -> candidate name
  // The right-hand side may be `window.X`, `document.X`, or a call whose first
  // argument is one of those (`document.currentScript ||
  // document.querySelector(...)`). The lookahead accepts a following `(` so
  // chain_09's `var cs = document.currentScript || document.querySelector(...)`
  // binds `cs` to `currentScript`; without it the `cs.dataset.embed` read is
  // misattributed to the local `dataset` candidate instead.
  const aliasPattern = /\b(?:var|let|const)\s+([A-Za-z_$][\w$]*)\s*=\s*(?:window|document)\.([A-Za-z_$][\w$]*)(?=\s*(?:\(|\|\||;|\)|$))/g;
  let aliasMatch;
  while ((aliasMatch = aliasPattern.exec(code)) !== null) {
    const [, alias, name] = aliasMatch;
    if (reads[name] && !aliases.has(alias)) aliases.set(alias, name);
  }
  // Document-object aliases: `var doc = document`, so `doc.X` is `document.X`.
  const docAliases = new Set();
  const docAliasPattern = /\b(?:var|let|const)\s+([A-Za-z_$][\w$]*)\s*=\s*document\s*(?:;|\)|\|\||\n|$)/g;
  while ((aliasMatch = docAliasPattern.exec(code)) !== null) docAliases.add(aliasMatch[1]);
  const docReadPattern = /\b([A-Za-z_$][\w$]*)\s*\.\s*([A-Za-z_$][\w$]*)/g;
  while ((aliasMatch = docReadPattern.exec(code)) !== null) {
    const [, base, name] = aliasMatch;
    if ((base === "document" || docAliases.has(base)) && reads[name] && !aliases.has(name)) {
      // The candidate is read straight off the document; no alias indirection
      // is needed, but recording it keeps the shape selector's read set
      // complete when the page also uses a local (`var scripts = doc.scripts`).
      aliases.set(name, name);
    }
  }

  // Pass 2: dotted reads. A chain is rooted at the first segment that names a
  // candidate, so `window.stageC.path` records `stageC.path` on stageC and
  // `window.APP_CONFIG.debug.enabled` records `APP_CONFIG.debug.enabled` on
  // APP_CONFIG (the intermediate `debug` is not itself a candidate). A chain
  // whose head is a tracked alias is rewritten to the candidate name. When no
  // segment names a candidate the chain is attributed to its last segment, as
  // before.
  //
  // An alias head takes precedence over a candidate root: `cs.dataset.embed`
  // with `cs` an alias for `currentScript` and `dataset` also a candidate must
  // record `currentScript.dataset.embed`, because the read is rooted at the
  // clobbered global `currentScript`, not at the local `dataset` binding. The
  // alias is the binding the page actually dereferenced first.
  const pattern = /\b([A-Za-z_$][\w$]*(?:\s*\.\s*[A-Za-z_$][\w$]*)*)\s*\.\s*([A-Za-z_$][\w$]*)/g;
  let match;
  while ((match = pattern.exec(code)) !== null) {
    const [, chain, prop] = match;
    const segments = chain.split(".").map(segment => segment.trim());

    if (segments.length === 1 && aliases.has(segments[0])) {
      const base = aliases.get(segments[0]);
      // The alias stands for the candidate, so record the read rooted at it.
      reads[base].add(prop);
      chains[base].add(`${base}.${prop}`);
      continue;
    }

    // Multi-segment chain whose head is an alias: rewrite the head to the
    // candidate and keep the remaining segments as the read chain.
    if (segments.length > 1 && aliases.has(segments[0])) {
      const base = aliases.get(segments[0]);
      const rest = segments.slice(1);
      reads[base].add(rest[0]);
      chains[base].add([base, ...rest, prop].join("."));
      continue;
    }

    const rootIndex = segments.findIndex(segment => reads[segment]);
    if (rootIndex === -1) {
      const base = segments.pop();
      if (reads[base]) {
        reads[base].add(prop);
        chains[base].add([...segments, prop].join("."));
      }
      continue;
    }

    const root = segments[rootIndex];
    const rest = segments.slice(rootIndex + 1);
    // The property read on `root` is the segment immediately after it. When the
    // candidate is the last segment of the chain group (rest is empty), that
    // segment is the regex's separate `prop` capture — e.g. `head.appendChild`
    // matches with chain="document.head", prop="appendChild", so the read on
    // `head` is `appendChild`. Using `rest[0]` unconditionally here would add
    // `undefined` (serialised as a spurious `null` property read).
    const nextProp = rest.length ? rest[0] : prop;
    reads[root].add(nextProp);
    chains[root].add([root, ...rest, prop].join("."));
  }
  const toArray = obj => Object.fromEntries(
    Object.entries(obj).map(([name, set]) => [name, [...set]]));
  return { reads: toArray(reads), chains: toArray(chains) };
}

// A taint source is a window/document property read. Its string argument is the
// clobbered name, and its location is the instrumented read site, which gives a
// deterministic execution order for the chain report.
function sourceReads(flow) {
  const taintInfo = flow.taintedValue && flow.taintedValue.taintInfo;
  const sources = (taintInfo && taintInfo.taintSource) || [];
  const reads = [];
  for (const source of sources) {
    const operation = source.operation || {};
    const args = operation.arguments || [];
    for (const value of args) {
      if (typeof value === "string" && identifier.test(value)) {
        reads.push({ name: value, location: source.location });
      }
    }
  }
  return reads;
}

// A flow signature identifies a recorded flow without depending on the concrete
// tainted value, which legitimately differs between runs.
function flowSignature(flow) {
  const reads = sourceReads(flow).map(read => `${read.name}@${read.location}`).sort();
  const sink = flow.taintedValue && flow.taintedValue.taintInfo && flow.taintedValue.taintInfo.taintSink;
  return `${flow.sourceReason || "?"}|${flow.sinkReason || "?"}|${reads.join(",")}|${sink ? sink.location : "?"}`;
}

function describeFlows(flows) {
  return flows.map(flow => ({
    sourceReason: flow.sourceReason,
    sinkReason: flow.sinkReason,
    reads: sourceReads(flow),
    signature: flowSignature(flow)
  }));
}
async function runScan(roundName, names) {
  const roundWorkspace = `${workspaceRoot}/${roundName}`;
  const roundConfig = path.join(outputDir, `${roundName}.scheduler.yml`);
  const readInfo = propertyReads(pageSource, names);
  const markup = markupFor(names, readInfo);
  const url = new URL(baseUrl.href);
  if (markup) url.hash = encodeURIComponent(markup);
  const template = await fs.readFile(templatePath, "utf8");
  const config = template
    .replace("__TEST_NAME__", `${runId}-${roundName}`)
    .replace("__WORKSPACE__", roundWorkspace)
    .replace("__SEED_URL__", JSON.stringify(url.href));
  await fs.writeFile(roundConfig, config);

  const result = spawnSync(process.execPath, [
    "./scheduler.js", "--scheduler-config", roundConfig,
    "--crawler-config", browserConfigPath
  ], {
    cwd: crawlerSrcDir,
    stdio: "inherit",
    env: {
      ...process.env,
      HULK_INJECT_MARKUP: markup,
      HULK_INJECT_PROBE_READS: JSON.stringify(readInfo.reads),
      HULK_INJECT_PROBE_CHAINS: JSON.stringify(readInfo.chains)
    }
  });
  if (result.error) throw result.error;
  if (result.status !== 0) throw new Error(`Hulk scheduler exited with status ${result.status} for ${roundName}`);

  const traceFiles = await findFiles(path.join(hulkDir, roundWorkspace), "taintflows.json");
  const poolFiles = await findFiles(path.join(hulkDir, roundWorkspace), "clobberableSourcePool.json");
  if (!traceFiles.length || !poolFiles.length) {
    throw new Error(`${roundName} produced no taint trace or source inventory.`);
  }
  const flows = JSON.parse(await fs.readFile(traceFiles[0], "utf8"));
  const pool = JSON.parse(await fs.readFile(poolFiles[0], "utf8"));
  const observed = [
    ...(pool["SOURCE-FROM-WINDOW"] || []),
    ...(pool["SOURCE-FROM-DOCUMENT"] || [])
  ].filter((name, index, all) => typeof name === "string" && identifier.test(name) && all.indexOf(name) === index);
  return { flows, observed, tracePath: traceFiles[0], roundWorkspace };
}

/**
 * Read each injected name's resolution and every property read the page makes
 * on it, so a read the candidate grammar cannot satisfy is reported as a
 * coverage gap rather than a silent zero-flow verdict.
 */
async function collectGaps(roundWorkspace, names) {
  const resolutionFiles = await findFiles(path.join(hulkDir, roundWorkspace), "clobberResolution.json");
  if (!resolutionFiles.length) return [];

  const gaps = [];
  for (const file of resolutionFiles) {
    const resolution = JSON.parse(await fs.readFile(file, "utf8"));
    for (const name of names) {
      const entry = resolution[name];
      if (!entry) continue;
      for (const [prop, type] of Object.entries(entry.reads || {})) {
        if (type !== "undefined") continue;
        gaps.push({
          name,
          property: prop,
          resolvedAs: entry.resolved,
          isElement: entry.isElement,
          tagName: entry.tagName,
          reason: entry.isElement
            ? `${prop} is not a reflected IDL attribute of ${entry.tagName}, so the candidate grammar cannot supply it.`
            : `${name} resolved to ${entry.resolved}, which has no ${prop} property.`
        });
      }
      for (const [chain, type] of Object.entries(entry.chains || {})) {
        if (type !== "undefined") continue;
        // A one-level prop already reported above covers the same failure.
        if (chain.includes(".") && (entry.reads || {})[chain.split(".").pop()] !== "undefined") continue;
        gaps.push({
          name,
          property: chain,
          resolvedAs: entry.resolved,
          isElement: entry.isElement,
          tagName: entry.tagName,
          reason: `The read chain ${chain} resolves to undefined on ${entry.resolved}, so the injected shape does not satisfy it.`
        });
      }
    }
  }
  return gaps;
}

async function main() {
  const report = {
    fixture: baseUrl.href,
    candidateGrammar: "anchor(id,name,href)",
    rounds: [],
    ablations: [],
    coverageGaps: [],
    skippedSupplied: [],
    errors: []
  };

  // Fetch the page source once so the scanner knows which properties the page
  // actually reads on each candidate name. The runtime cannot supply this: a
  // read yielding undefined leaves no taint record at all.
  pageSource = await fetchPageSource();
  if (pageSource === null) {
    report.errors.push(`Could not read the fixture source at ${baseUrl.href}; read probing is disabled.`);
  }

  // Round 0 runs with no injected anchors. Its flows are the page's own: either
  // from the fixture's documented payload or from the site's defaults.
  console.log("[baseline] Scanning with zero injected anchors.");
  const baseline = await runScan("round-baseline", []);
  const baselineFlows = describeFlows(baseline.flows);
  report.rounds.push({ label: "baseline", injected: [], observed: baseline.observed, flows: baselineFlows });
  console.log(`[baseline] observed=${JSON.stringify(baseline.observed)} flows=${baselineFlows.length}`);

  // Candidate set: every named property the page reads. Three sources feed it:
  //
  //   1. The baseline's observed window/document reads. These are the reads the
  //      runtime actually recorded with zero injected markup.
  //   2. The names the page source reads on, parsed by propertyReads. The
  //      baseline alone is not enough: a payload-free page whose defaults are
  //      plain objects (`window.stageA = window.stageA || { enabled: false }`)
  //      records *no* window-property source at baseline, because the default
  //      is an object literal, not a clobberable element. Without the source
  //      pass the candidate set would be empty and nothing would be injected.
  //   3. The names the page reads *through `document`* (`document.currentScript`,
  //      `document.scripts`, or through a `var doc = document` alias). These are
  //      the document-rooted clobbering primitives: the named element collection
  //      answers them, not a window global. `sourceReadNames` misses them (the
  //      read's base is the host object `document`, and a local alias like
  //      `var cs = document.currentScript` shadows the name), so a payload-free
  //      fixture that reads only `document.currentScript` would never seed the
  //      name and the img carrier would never be synthesized. `documentRootedNames`
  //      already computes this set for shape selection; seeding candidates from
  //      it is what makes the `<img name="currentScript">` primitive reachable
  //      without the fixture shipping its own payload. Method calls are
  //      excluded (`documentRootedValueNames`): an element named
  //      `createElement` shadows the IDL method and breaks the page.
  //
  // Names the page already supplies in its own markup are excluded: injecting a
  // shape for a name the fixture defines itself would displace that shape,
  // because the injected markup lands ahead of it.
  const supplied = namesSuppliedByPage(pageSource);
  const sourceNames = pageSource
    ? Object.keys(propertyReads(pageSource, sourceReadNames(pageSource)).reads)
    : [];
  const documentRooted = pageSource ? [...documentRootedValueNames(pageSource)] : [];
  const candidatePool = [...new Set([...baseline.observed, ...sourceNames, ...documentRooted])]
    .filter(name => identifier.test(name));
  const candidates = candidatePool.filter(name => !supplied.has(name));
  report.skippedSupplied = candidatePool.filter(name => supplied.has(name));
  if (report.skippedSupplied.length) {
    console.log(`[candidates] Skipping ${report.skippedSupplied.length} name(s) the page supplies itself: ${report.skippedSupplied.join(", ")}`);
  }
  const capped = candidates.slice(0, maxTargets);
  if (candidates.length > capped.length) {
    report.errors.push(`Candidate set truncated from ${candidates.length} to ${capped.length}.`);
  }

  // Full-set run: this is the reference the ablations are compared against.
  console.log(`[full-set] Scanning with ${capped.length} anchor(s): ${capped.join(", ")}`);
  const full = await runScan("round-fullset", capped);
  const fullFlows = describeFlows(full.flows);
  report.rounds.push({ label: "full-set", injected: [...capped], observed: full.observed, flows: fullFlows });
  console.log(`[full-set] flows=${fullFlows.length}`);

  // Reads the injected anchors could not satisfy. These are coverage gaps in
  // the candidate grammar, not evidence that the page is safe.
  report.coverageGaps = await collectGaps(full.roundWorkspace, capped);
  for (const gap of report.coverageGaps) {
    console.log(`[gap] ${gap.name}.${gap.property} -> undefined (${gap.reason})`);
  }

  if (!fullFlows.length) {
    report.verdict = "no-flow";
    report.verdictReason = report.coverageGaps.length
      ? `No sink flow was recorded, and ${report.coverageGaps.length} read(s) the candidate grammar cannot satisfy: `
        + report.coverageGaps.map(gap => `${gap.name}.${gap.property}`).join(", ") + "."
      : "No sink flow was recorded with the full candidate set injected.";
  } else {
    const ablatable = capped.slice(0, maxAblations);
    for (const name of ablatable) {
      const subset = capped.filter(other => other !== name);
      console.log(`[ablate] Removing "${name}" (${subset.length} anchor(s) remain).`);
      let ablation;
      try {
        ablation = await runScan(`ablate-${name}`, subset);
      } catch (error) {
        report.errors.push(`Ablation of ${name} failed: ${error.message}`);
        continue;
      }
      const ablationFlows = describeFlows(ablation.flows);
      const baselineSignatures = new Set(fullFlows.map(flow => flow.signature));
      const surviving = ablationFlows.filter(flow => baselineSignatures.has(flow.signature));
      const necessary = surviving.length < fullFlows.length;
      report.ablations.push({
        removed: name,
        injected: subset,
        flowCount: ablationFlows.length,
        baselineFlowCount: fullFlows.length,
        survivingSignatures: surviving.map(flow => flow.signature),
        lostSignatures: fullFlows
          .filter(flow => !surviving.some(other => other.signature === flow.signature))
          .map(flow => flow.signature),
        necessary,
        observed: ablation.observed,
        flows: ablationFlows
      });
      console.log(`[ablate] ${name}: ${necessary ? "NECESSARY" : "not necessary"} (${surviving.length}/${fullFlows.length} flows survive)`);
    }

    const necessaryNames = report.ablations.filter(row => row.necessary).map(row => row.removed);
    const unnecessaryNames = report.ablations.filter(row => !row.necessary).map(row => row.removed);

    // Order the necessary reads by their instrumented source location. This is
    // the observed order in which the chain's properties are read.
    const readOrder = [];
    for (const flow of fullFlows) {
      for (const read of flow.reads) {
        if (!necessaryNames.includes(read.name)) continue;
        if (!readOrder.some(entry => entry.name === read.name && entry.location === read.location)) {
          readOrder.push(read);
        }
      }
    }
    readOrder.sort((a, b) => a.location - b.location);

    report.necessary = necessaryNames;
    report.notNecessary = unnecessaryNames;
    report.chain = readOrder;
    report.chainLength = new Set(readOrder.map(read => read.name)).size;
    report.sinks = [...new Set(fullFlows.map(flow => flow.sinkReason))];
    report.verdict = report.chainLength >= 2 ? "chain" : report.chainLength === 1 ? "single-gadget" : "no-chain";
    report.verdictReason = report.chainLength >= 2
      ? `${report.chainLength} necessary properties read in order ${readOrder.map(read => `${read.name}@${read.location}`).join(" -> ")}.`
      : report.chainLength === 1
        ? `Only one necessary property (${readOrder.map(read => read.name).join(", ")}); the remaining properties reach unrelated operations or the sink independently.`
        : "No property in the candidate set was necessary for the recorded sink flow.";
  }

  // Record the element tag the candidate grammar chose for each necessary
  // name, so the report shows the synthesized shape (anchor vs form vs data
  // carrier) rather than only the verdict. Computed before the write so it
  // lands in the JSON.
  report.shapes = Object.fromEntries(
    (report.necessary || []).map(name => {
      const markup = candidateFor(name, propertyReads(pageSource, [name]));
      const tag = /<(\w+)/.exec(markup);
      return [name, tag ? tag[1].toLowerCase() : "?"];
    }));

  const summaryPath = path.join(outputDir, "necessity-report.json");
  await fs.writeFile(summaryPath, JSON.stringify(report, null, 2));
  const markupPath = path.join(outputDir, "necessary-chain-markup.html");
  await fs.writeFile(markupPath, markupFor(report.necessary || []));

  console.log("");
  console.log(`Verdict: ${report.verdict}`);
  console.log(`Reason:  ${report.verdictReason}`);
  if (report.necessary) console.log(`Necessary: ${report.necessary.join(", ")}`);
  if (report.notNecessary && report.notNecessary.length) console.log(`Not necessary: ${report.notNecessary.join(", ")}`);
  console.log(`Report: ${summaryPath}`);
  console.log(`Markup: ${markupPath}`);
}

// Exported for the offline regression tests (evaluation/test_audit.py), which
// exercise the candidate-seeding rules without a browser. Guarded so a normal
// scan still runs main() unconditionally.
module.exports = {
  namesSuppliedByPage,
  sourceReadNames,
  documentRootedNames,
  documentRootedValueNames,
  propertyReads,
  candidateFor,
  needsImgShape
};

if (require.main === module) {
  main().catch(error => {
    console.error(error.stack || error.message);
    process.exitCode = 1;
  });
}
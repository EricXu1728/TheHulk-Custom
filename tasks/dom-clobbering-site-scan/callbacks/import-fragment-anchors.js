module.exports = { importFragmentAnchorsCb };

/**
 * Import scriptless anchors encoded in HULK_INJECT_MARKUP *before* the site's
 * scripts run, so a scan can test a site's named-property gadgets even when the
 * site itself does not parse HTML from its fragment.
 *
 * ## Why the anchors are rewritten into the served HTML
 *
 * An earlier version appended the anchors from an init script with a polling
 * loop. That injected them, but *after* the page's synchronous script had run:
 * `window.stageC = window.stageC || { path: "/local/" }` installed its default,
 * and an anchor appended later cannot clobber a property that already holds a
 * value. The anchors were present and still inert.
 *
 * Playwright's `page.route` rewrites the HTML document before the parser sees
 * it, placing the markup ahead of the first `<script>`. That is the ordering the
 * fixtures document, and it is what makes clobbering possible at all.
 *
 * ## Relationship to the proxy
 *
 * The proxy rewrites HTML responses too (it instruments inline JavaScript), and
 * its cache is keyed by `host:port` plus path, so it cannot distinguish two
 * rounds that differ only in injected markup. Rewriting on the client side,
 * after the proxy, keeps each round's markup distinct without perturbing the
 * cache key.
 *
 * ## Env
 *
 * - `HULK_INJECT_MARKUP` — markup to insert. Empty means nothing to do.
 * - `HULK_INJECT_PROBE_READS` — JSON map of `name -> [property, ...]` listing
 *   the reads the scanner wants probed on each injected name.
 * - `HULK_INJECT_DEBUG` — `1` enables the `[HULK-INJECT]` console probes.
 */
const fs = require("fs").promises;
const path = require("path");

async function importFragmentAnchorsCb(visitor, page) {
  const markup = process.env.HULK_INJECT_MARKUP;
  const probeReads = parseProbeReads(process.env.HULK_INJECT_PROBE_READS);
  const probeChains = parseProbeChains(process.env.HULK_INJECT_PROBE_CHAINS);
  const debug = process.env.HULK_INJECT_DEBUG === "1";
  const log = (...args) => { if (debug) console.error("[HULK-INJECT]", ...args); };
  if (!markup) return;

  // Only `document` responses are rewritten; every other resource is passed
  // through untouched, including the proxy-instrumented JavaScript.
  await page.route("**/*", async (route) => {
    const request = route.request();
    if (request.resourceType() !== "document") {
      await route.continue();
      return;
    }

    let response;
    try {
      response = await route.fetch();
    } catch {
      await route.continue();
      return;
    }

    let body;
    try {
      body = await response.text();
    } catch {
      await route.fulfill({ response });
      return;
    }

    const rewritten = insertMarkupAfterBody(body, markup);
    if (rewritten === null) {
      // No <body> to anchor the insertion against. Serve the original rather
      // than guessing at a position.
      await route.fulfill({ response });
      return;
    }

    log("rewriting document", request.url().slice(0, 60));
    await route.fulfill({ response, body: rewritten });
  });

  page.on("load", async () => {
    const names = injectedNames(markup);
    try {
      const resolution = await page.evaluate(probeClobberResolution, { names, reads: probeReads, chains: probeChains });
      if (visitor && visitor.webpageCrawlerFolder) {
        const target = path.join(visitor.webpageCrawlerFolder, "clobberResolution.json");
        await fs.mkdir(path.dirname(target), { recursive: true });
        await fs.writeFile(target, JSON.stringify(resolution, null, 2));
      }
      log("post-load:", JSON.stringify(resolution));
    } catch (e) {
      log("post-load failed:", e.message);
    }
  });
}

/**
 * Record how each injected name resolved, and what type every property read the
 * scanner cares about produced on it.
 *
 * This is what separates "the candidate grammar cannot satisfy this read" from
 * "the read never happened". A read that yields `undefined` drops the taint at
 * that point, because TaintHelper.createTaintValue returns undefined and null
 * unchanged, so nothing downstream of it can reach a sink.
 *
 * `reads` probes one-level properties (`value[prop]`). `chains` probes full
 * dotted chains (`value[a][b]`), which is what the two-form collection shape
 * has to satisfy: a one-level probe of `plugins` on the collection cannot see
 * whether `plugins.autoload` resolves.
 *
 * Serialized into the page, so it must not close over module scope.
 */
function probeClobberResolution({ names, reads, chains }) {
  const resolution = {};
  for (const name of names) {
    let value;
    try { value = window[name]; } catch { value = undefined; }

    const entry = {
      resolved: value === undefined ? "undefined" : String(value),
      isElement: value instanceof Element,
      tagName: value && value.tagName ? String(value.tagName) : null,
      reads: {},
      chains: {}
    };

    for (const prop of reads[name] || []) {
      let sub;
      try { sub = value == null ? undefined : value[prop]; } catch { sub = undefined; }
      entry.reads[prop] = typeof sub;
    }

    for (const chain of (chains && chains[name]) || []) {
      const segments = chain.split(".");
      let sub = value;
      for (const segment of segments) {
        try { sub = sub == null ? undefined : sub[segment]; } catch { sub = undefined; }
      }
      entry.chains[chain] = sub === undefined ? "undefined" : typeof sub;
    }

    resolution[name] = entry;
  }
  return resolution;
}

function injectedNames(markup) {
  const names = [];
  const pattern = /\bid="([^"]+)"/g;
  let match;
  while ((match = pattern.exec(markup)) !== null) {
    if (!names.includes(match[1])) names.push(match[1]);
  }
  return names;
}

function parseProbeReads(raw) {
  if (!raw) return {};
  try {
    const parsed = JSON.parse(raw);
    return parsed && typeof parsed === "object" ? parsed : {};
  } catch {
    return {};
  }
}

function parseProbeChains(raw) {
  return parseProbeReads(raw);
}

/**
 * Insert markup immediately after the opening <body> tag.
 *
 * Returns null when the document has no <body> element, so the caller can serve
 * the original response instead of inventing a position.
 */
function insertMarkupAfterBody(html, markup) {
  const match = /<body\b[^>]*>/i.exec(html);
  if (!match) return null;
  const insertAt = match.index + match[0].length;
  return `${html.slice(0, insertAt)}\n${markup}\n${html.slice(insertAt)}`;
}

module.exports = { importFragmentAnchorsCb };

/**
 * Import scriptless anchors encoded in the page URL fragment before the site's
 * scripts run. This lets a scan test a site's named-property gadgets even when
 * the site itself does not parse HTML from its fragment.
 */
async function importFragmentAnchorsCb(visitor, page) {
  // addInitScript runs in the page before its application scripts. The URL
  // fragment is test input; it is not normally parsed as HTML by the browser.
  //
  // Playwright runs an init script on the initial about:blank document, where
  // the fragment is present but document.documentElement is still null because
  // the parser has not produced an element yet. The import therefore defers to
  // DOMContentLoaded instead of requiring an element up front.
  await page.addInitScript(() => {
    if (document.documentElement && document.documentElement.hasAttribute("data-hulk-fragment-imported")) return;

    let markup;
    try {
      markup = decodeURIComponent(window.location.hash.slice(1));
    } catch {
      return;
    }
    if (!markup || !markup.includes("<a")) return;

    const importAnchors = () => {
      if (!document.documentElement) return false;
      if (document.documentElement.hasAttribute("data-hulk-fragment-imported")) return true;

      const parsed = new DOMParser().parseFromString(markup, "text/html");
      const anchors = parsed.body.querySelectorAll("a");
      if (!anchors.length) return true;

      document.documentElement.setAttribute("data-hulk-fragment-imported", "");
      for (const input of anchors) {
        // Copy only the allowed candidate attributes. Scripts, event handlers,
        // and other source markup are not inserted by this import callback.
        const anchor = document.createElement("a");
        for (const attribute of ["id", "name", "href", "rel"]) {
          if (input.hasAttribute(attribute)) {
            anchor.setAttribute(attribute, input.getAttribute(attribute));
          }
        }
        anchor.hidden = true;
        // Appending the anchor lets the browser expose its id/name through named
        // access where browser rules permit. Hidden affects rendering, not naming.
        document.documentElement.appendChild(anchor);
      }

      // The fragment is the supplied test payload. Clear it after import so a
      // site's own hash importer does not append duplicate elements.
      history.replaceState(history.state, "", `${location.pathname}${location.search}`);
      return true;
    };

    if (importAnchors()) return;
    // Defer until the document element exists. This still runs before the page's
    // own scripts execute, because DOMContentLoaded follows parsing.
    //
    // The initial about:blank document reports readyState "complete", so a
    // readyState check alone would never register a listener there. Poll instead,
    // and stop as soon as the markup is imported or the fragment is gone.
    let attempts = 0;
    const timer = setInterval(() => {
      attempts += 1;
      if (importAnchors() || attempts >= 200) clearInterval(timer);
    }, 1);
  });
}

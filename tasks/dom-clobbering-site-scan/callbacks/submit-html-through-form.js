module.exports = { submitHTMLThroughFormCb };

/**
 * Optional app-input mode: fill the selected field and click its submit control.
 * This exercises the app's chosen input workflow, but does not prove that a
 * remote attacker can reach or submit that field.
 */
async function submitHTMLThroughFormCb(visitor, page) {
  const fieldSelector = process.env.HULK_FORM_FIELD_SELECTOR;
  const submitSelector = process.env.HULK_FORM_SUBMIT_SELECTOR;
  if (!fieldSelector && !submitSelector) return;
  if (!fieldSelector || !submitSelector) {
    throw new Error("Set both HULK_FORM_FIELD_SELECTOR and HULK_FORM_SUBMIT_SELECTOR.");
  }

  const markup = process.env.HULK_INJECT_MARKUP || "";
  // Selectors are supplied by the operator because this task cannot infer a
  // site's editor field or submit control generically.
  await page.locator(fieldSelector).fill(markup);
  await page.locator(submitSelector).click();
  const settleMs = Number(process.env.HULK_FORM_SETTLE_MS || 200);
  if (settleMs > 0) await page.waitForTimeout(settleMs);
}

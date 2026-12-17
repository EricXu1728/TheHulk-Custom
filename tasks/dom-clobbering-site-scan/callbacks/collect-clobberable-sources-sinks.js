module.exports = {
  collectSourcesSinksPerPageCallbacks
};

const fs = require("fs").promises;
const path = require("path");

async function collectSourcesSinksPerPageCallbacks(visitor, page) {
  const inventory = await page.mainFrame().evaluate(() => {
    try {
      return {
        clobberableSources: window.J$$.analysis.clobberableSources || {},
        clobberableSourcePool: window.J$$.analysis.clobberableSourcePool || {},
        clobberableSinks: window.J$$.analysis.clobberableSinks || {}
      };
    } catch {
      return {
        clobberableSources: {},
        clobberableSourcePool: {},
        clobberableSinks: {}
      };
    }
  });

  await Promise.all([
    fs.writeFile(
      path.join(visitor.webpageCrawlerFolder, "clobberableSources.json"),
      JSON.stringify(inventory.clobberableSources, null, 2)
    ),
    fs.writeFile(
      path.join(visitor.webpageCrawlerFolder, "clobberableSourcePool.json"),
      JSON.stringify(inventory.clobberableSourcePool, null, 2)
    ),
    fs.writeFile(
      path.join(visitor.webpageCrawlerFolder, "clobberableSinks.json"),
      JSON.stringify(inventory.clobberableSinks, null, 2)
    )
  ]);
}

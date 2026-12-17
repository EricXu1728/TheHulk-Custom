#!/usr/bin/env node
// Keep this task usable with the Node versions commonly bundled with TheHulk.
//
// This file orchestrates repeated Hulk browser scans:
//   1. Run the page and read Hulk's trace plus named-source inventory.
//   2. Create anchors for newly observed window/document names.
//   3. Re-run with all accumulated anchors.
//   4. Stop on an injected-name flow to a sink, no new names, or a round limit.
//
// This is iterative candidate-state search. It does not build a source-code
// graph of gadgets or prove every newly observed read was caused by an anchor.
const fs = require("fs").promises;
const path = require("path");
const { spawnSync } = require("child_process");

const taskDir = __dirname;
const hulkDir = path.resolve(taskDir, "../..");
const crawlerSrcDir = path.join(hulkDir, "crawler", "src");
const runId = process.env.HULK_RUN_ID;
const outputDir = process.env.HULK_OUTPUT_DIR;
const workspaceRoot = process.env.HULK_WORKSPACE;
const templatePath = path.join(taskDir, "config.scheduler.template.yml");
const browserConfigPath = process.env.HULK_BROWSER_CONFIG;
const maxRounds = Number(process.env.HULK_MAX_ROUNDS || 12);
const maxTargets = Number(process.env.HULK_MAX_TARGETS || 80);
const formFieldSelector = process.env.HULK_FORM_FIELD_SELECTOR || "";
const formSubmitSelector = process.env.HULK_FORM_SUBMIT_SELECTOR || "";
if (Boolean(formFieldSelector) !== Boolean(formSubmitSelector)) {
  throw new Error("Field-based scanning requires both a field selector and a submit selector.");
}
const submitThroughForm = Boolean(formFieldSelector && formSubmitSelector);
const baseUrl = new URL(process.env.HULK_SITE_URL);
// Optional seed anchors can be supplied in the URL fragment. The before-load
// callback imports selected attributes before page scripts run. Remove the
// fragment from the app URL after reading it, to avoid triggering its hash logic.
let initialFragment = "";
try { if (baseUrl.hash) initialFragment = decodeURIComponent(baseUrl.hash.slice(1)); }
catch { console.warn("URL fragment is not valid percent-encoding; ignoring it as an initial anchor payload."); }
const initialMarkup = /<a\b/i.test(initialFragment) ? initialFragment : "";
if (initialMarkup) baseUrl.hash = "";
const candidateHref = process.env.HULK_CANDIDATE_HREF || baseUrl.href;
// Names in targets will be added to generated markup on later scans. Explicit
// seed anchors are preserved verbatim; generated anchors are made below.
const targets = new Set(extractAnchorNames(initialMarkup));
const initialTargets = new Set(targets);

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

function extractAnchorNames(markup) {
  // This regex reads quoted id/name attributes on anchors only. It is not a
  // general HTML parser and does not cover every DOM-clobbering structure.
  const names = [];
  for (const match of markup.matchAll(/<a\b([^>]*)>/gi)) {
    const attrs = match[1];
    for (const attribute of ["id", "name"]) {
      const found = attrs.match(new RegExp(`\\b${attribute}\\s*=\\s*(["'])(.*?)\\1`, "i"));
      if (found && /^[A-Za-z_$][\w$]*$/.test(found[2])) names.push(found[2]);
    }
  }
  return names;
}

function escapeAttribute(value) {
  return String(value).replace(/&/g, "&amp;").replace(/"/g, "&quot;").replace(/</g, "&lt;");
}

function currentMarkup() {
  // One simple scriptless anchor per discovered name. All generated anchors are
  // included together, so candidates can interact during the same page run.
  const generated = [...targets].filter(name => !initialTargets.has(name)).map(name =>
    `<a id="${escapeAttribute(name)}" name="${escapeAttribute(name)}" href="${escapeAttribute(candidateHref)}">${escapeAttribute(name)}</a>`
  );
  return [initialMarkup, ...generated].filter(Boolean).join("\n");
}

function sourceNames(flow) {
  // Extract string arguments from Hulk's taint-source operations. These names
  // let the task associate a sink flow with one of the names it injected.
  const taintInfo = flow.taintedValue && flow.taintedValue.taintInfo;
  const sources = taintInfo && taintInfo.taintSource || [];
  const names = [];
  for (const source of sources) {
    const args = source.operation && source.operation.arguments || [];
    for (const value of args) {
      if (typeof value === "string") names.push(value);
    }
  }
  return names;
}

async function main() {
  const template = await fs.readFile(templatePath, "utf8");
  const summary = [];
  let completeFlowPath = null;
  let completeExploitPath = null;
  let completedTargets = [];

  for (let round = 0; round < maxRounds; round++) {
    const roundName = `round-${String(round).padStart(2, "0")}`;
    const roundWorkspace = `${workspaceRoot}/${roundName}`;
    const roundConfig = path.join(outputDir, `${roundName}.scheduler.yml`);
    const markup = currentMarkup();
    const url = new URL(baseUrl.href);
    // Fragment mode is imported by a before-load callback. Form mode submits
    // this same markup using the configured field and submit selectors.
    if (markup && !submitThroughForm) url.hash = encodeURIComponent(markup);
    const config = template
      .replace("__TEST_NAME__", `${runId}-${roundName}`)
      .replace("__WORKSPACE__", roundWorkspace)
      .replace("__SEED_URL__", JSON.stringify(url.href));
    await fs.writeFile(roundConfig, config);

    console.log(`[${roundName}] Scanning with ${targets.size} clobber target(s) injected.`);
    const result = spawnSync(process.execPath, [
      "./scheduler.js", "--scheduler-config", roundConfig,
      "--crawler-config", browserConfigPath
    ], {
      cwd: crawlerSrcDir,
      stdio: "inherit",
      // The form callback reads this value; fragment mode also uses the encoded
      // URL above and imports it before the site's own scripts execute.
      env: { ...process.env, HULK_INJECT_MARKUP: markup }
    });
    if (result.error) throw result.error;
    if (result.status !== 0) throw new Error(`Hulk scheduler exited with status ${result.status}`);

    const traceFiles = await findFiles(path.join(hulkDir, roundWorkspace), "taintflows.json");
    const poolFiles = await findFiles(path.join(hulkDir, roundWorkspace), "clobberableSourcePool.json");
    if (!traceFiles.length || !poolFiles.length) {
      throw new Error(`${roundName} did not produce a taint trace and clobberable-source inventory.`);
    }
    const tracePath = traceFiles[0];
    const poolPath = poolFiles[0];
    const flows = JSON.parse(await fs.readFile(tracePath, "utf8"));
    const pool = JSON.parse(await fs.readFile(poolPath, "utf8"));
    const observedTargets = [
      ...(pool["SOURCE-FROM-WINDOW"] || []),
      ...(pool["SOURCE-FROM-DOCUMENT"] || [])
    ].filter((name, index, all) =>
      typeof name === "string" && /^[A-Za-z_$][\w$]*$/.test(name) && all.indexOf(name) === index
    );
    const newTargets = observedTargets.filter(name => !targets.has(name));
    // These names were observed in this run but are not in the current injected
    // set. They are candidates for another round; this alone does not prove the
    // markup caused the reads.
    // This is the stronger signal: a trace has a modeled sink and its taint
    // provenance includes a name injected by this task. It still does not prove
    // that a real attacker can deliver the candidate markup through the app.
    const clobberFlows = flows.filter(flow =>
      flow.sinkReason && sourceNames(flow).some(name => targets.has(name))
    );
    const exploitFiles = await findFiles(path.dirname(tracePath), "exploit.json");

    summary.push({
      round,
      url: url.href,
      injectedTargets: [...targets],
      observedTargets,
      newTargets,
      taintFlowCount: flows.length,
      flowsFromInjectedTargets: clobberFlows.map(flow => ({
        sourceReason: flow.sourceReason,
        sinkReason: flow.sinkReason,
        sourceNames: sourceNames(flow)
      })),
      tracePath,
      sourcePoolPath: poolPath
    });

    if (clobberFlows.length) {
      completeFlowPath = tracePath;
      completeExploitPath = exploitFiles[0] || null;
      completedTargets = [...targets];
      break;
    }
    // No additional candidate names means search has reached a fixed point for
    // this run, workflow, and anchor grammar. It does not mean the page is safe.
    if (!newTargets.length) break;
    for (const name of newTargets) {
      if (targets.size >= maxTargets) break;
      targets.add(name);
    }
  }

  const summaryPath = path.join(outputDir, "discovery-summary.json");
  await fs.writeFile(summaryPath, JSON.stringify(summary, null, 2));
  if (completeFlowPath) {
    const markupPath = path.join(outputDir, "generated-chain-markup.html");
    const urlPath = path.join(outputDir, "generated-chain-url.txt");
    const markup = currentMarkup();
    const finalUrl = new URL(baseUrl.href);
    finalUrl.hash = encodeURIComponent(markup);
    await fs.writeFile(markupPath, markup);
    await fs.writeFile(urlPath, `${finalUrl.href}\n`);
    console.log("Found a taint flow from an injected DOM-clobbering target to a recorded sink.");
    console.log(`Targets injected: ${completedTargets.join(", ")}`);
    console.log(`Trace: ${completeFlowPath}`);
    console.log(`Exploit candidates: ${completeExploitPath || "not written"}`);
    console.log(`Generated markup: ${markupPath}`);
  } else {
    // A negative result means no qualifying flow was observed within the
    // configured round/target limits and the exercised browser workflow.
    console.log("No source-to-sink flow from injected targets was observed within the available rounds.");
    if (summary.length === 1 && summary[0].observedTargets.length === 0) {
      console.log("Hulk observed no clobberable window/document property reads on this page.");
      console.log("Check that this URL serves the intended app JavaScript and exercises the relevant workflow.");
    }
    console.log("Review the per-round source inventory and conditions; this does not prove the site is safe.");
  }
  console.log(`Round summary: ${summaryPath}`);
}

main().catch(error => {
  console.error(error.stack || error.message);
  process.exitCode = 1;
});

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

function markupFor(names) {
  return [...names].map(anchorFor).join("\n");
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
  const markup = markupFor(names);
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
    env: { ...process.env, HULK_INJECT_MARKUP: markup }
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
  return { flows, observed, tracePath: traceFiles[0] };
}

async function main() {
  const report = {
    fixture: baseUrl.href,
    candidateGrammar: "anchor(id,name,href)",
    rounds: [],
    ablations: [],
    errors: []
  };

  // Round 0 runs with no injected anchors. Its flows are the page's own: either
  // from the fixture's documented payload or from the site's defaults.
  console.log("[baseline] Scanning with zero injected anchors.");
  const baseline = await runScan("round-baseline", []);
  const baselineFlows = describeFlows(baseline.flows);
  report.rounds.push({ label: "baseline", injected: [], observed: baseline.observed, flows: baselineFlows });
  console.log(`[baseline] observed=${JSON.stringify(baseline.observed)} flows=${baselineFlows.length}`);

  // Candidate set: every named property the page reads.
  const candidates = baseline.observed.filter(name => identifier.test(name));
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

  if (!fullFlows.length) {
    report.verdict = "no-flow";
    report.verdictReason = "No sink flow was recorded with the full candidate set injected.";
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

main().catch(error => {
  console.error(error.stack || error.message);
  process.exitCode = 1;
});
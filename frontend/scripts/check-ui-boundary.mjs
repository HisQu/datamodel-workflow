#!/usr/bin/env node
// B1: reusable UI carries no feature flow (architecture audit of 3 Dec, W2). A button or a load
// status is used by hundreds of screens; whatever its imports load, every one of them loads and
// retests. So no module under ui/ may lead, through the modules it loads (importGraph.mjs), to a
// feature, a project or app part, the session, or a call to the server (api/http/httpClient). The
// app supplies such remedies instead (app/WorkingAppRemedies.tsx). A view of a feature may still
// load its own data: this holds reusable UI only (Johannes, 3 Dec 10:54).
//
// Each crossing is the edge where a ui/ module loads one outside ui/ that leads there without
// coming back into ui/.
// `ui-boundary-baseline.json` lists today's, each with its reason; it only shrinks (AGENTS.md,
// ratchet-baselines). A crossing that isn't listed fails, and so does a listed one that is gone.
//
//   npm run check:ui-boundary            the check (part of `npm run check:maintainability`)
//   npm run check:ui-boundary -- --list  every crossing, with one import path to what it reaches
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { cachedImports, EXTENSIONS, pathTo, withoutReason } from "./importGraph.mjs";

const SCRIPTS = path.dirname(fileURLToPath(import.meta.url));
const SOURCE = path.resolve(SCRIPTS, "..", "src");
const BASELINE = path.join(SCRIPTS, "ui-boundary-baseline.json");

/** What reusable UI may not reach: product flows above it, and the server client. */
const isFlow = (relative) => /^(features|projects|shell|app|session)\//.test(relative) || relative === "api/http/httpClient.ts";

function moduleFiles(folder) {
  return fs.readdirSync(folder, { withFileTypes: true }).flatMap((entry) => {
    const file = path.join(folder, entry.name);
    if (entry.isDirectory()) return moduleFiles(file);
    return EXTENSIONS.includes(path.extname(file)) && !/\.test\.tsx?$/.test(file) ? [file] : [];
  });
}

/** Each edge from a ui/ module to one outside ui/ that leads to a flow, with the path to the first flow found. */
export function uiCrossings(sourceRoot = SOURCE) {
  const relative = (file) => path.relative(sourceRoot, file).split(path.sep).join("/");
  const inUi = (file) => relative(file).startsWith("ui/");
  const importsOf = cachedImports();
  const reachedFlow = new Map();
  const flowFrom = (start) => {
    if (!reachedFlow.has(start)) {
      const previous = new Map([[start, null]]);
      const queue = [start];
      let found = null;
      while (found === null && queue.length > 0) {
        const file = queue.shift();
        if (isFlow(relative(file))) { found = pathTo(previous, file).map(relative); break; }
        // A ui/ module on the way is checked as a start of its own, so its crossing is named once.
        for (const next of importsOf(file)) if (!previous.has(next) && !inUi(next)) { previous.set(next, file); queue.push(next); }
      }
      reachedFlow.set(start, found);
    }
    return reachedFlow.get(start);
  };
  return moduleFiles(path.join(sourceRoot, "ui")).flatMap((file) => importsOf(file)
    .filter((next) => !inUi(next))
    .flatMap((next) => {
      const way = flowFrom(next);
      return way === null ? [] : [{ from: relative(file), to: relative(next), path: [relative(file), ...way] }];
    }));
}

/** What fails against `baseline`: crossings it doesn't list, and entries no crossing matches. */
export function compareWithBaseline(crossings, baseline) {
  const key = (edge) => `${edge.from} -> ${edge.to}`;
  const listed = new Set(baseline.map(key));
  const found = new Set(crossings.map(key));
  return { unlisted: crossings.filter((edge) => !listed.has(key(edge))), stale: baseline.filter((entry) => !found.has(key(entry))) };
}

function main() {
  const crossings = uiCrossings();
  if (process.argv.includes("--list")) {
    for (const edge of crossings) console.log(edge.path.join("\n  -> "));
    return;
  }
  const baseline = JSON.parse(fs.readFileSync(BASELINE, "utf8"));
  const missingReason = withoutReason(baseline);
  const { unlisted, stale } = compareWithBaseline(crossings, baseline);
  for (const edge of unlisted) {
    console.error(`check-ui-boundary: reusable UI now leads to a product flow:\n  ${edge.path.join("\n  -> ")}\nLet the app supply it (app/WorkingAppRemedies.tsx), or move the part to the feature that owns the flow.`);
  }
  for (const entry of stale) console.error(`check-ui-boundary: the baseline lists ${entry.from} -> ${entry.to}, which no longer leads to a flow; remove it (the baseline only shrinks).`);
  for (const entry of missingReason) console.error(`check-ui-boundary: the baseline entry ${entry.from} -> ${entry.to} gives no reason.`);
  if (unlisted.length > 0 || stale.length > 0 || missingReason.length > 0) process.exit(1);
  console.log(`check-ui-boundary: reusable UI leads to no product flow beyond the ${String(baseline.length)} listed.`);
}

if (process.argv[1] === fileURLToPath(import.meta.url)) main();

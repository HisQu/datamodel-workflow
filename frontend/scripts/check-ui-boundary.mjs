#!/usr/bin/env node
// B1: reusable UI carries no feature flow (architecture audit of 3 Dec, W2). A button or a load
// status is used by hundreds of screens; whatever its imports load, every one of them loads and
// retests. So no module under ui/ may lead, through the modules it loads (importGraph.mjs), to a
// feature, a project or app part, the session, or a call to the server (api/http/httpClient). The
// app supplies such remedies instead (app/WorkingAppRemedies.tsx). A view of a feature may still
// load its own data: this holds reusable UI only (Johannes, 3 Dec 10:54).
//
// Each way there is keyed by the edge where it leaves ui/ and the edge where it arrives, so an
// allowed way never covers a new one behind it. `ui-boundary-baseline.json` lists today's, each
// with its reason; it only shrinks (AGENTS.md, ratchet-baselines). A way that isn't listed fails,
// and so does a listed one that is gone.
//
//   npm run check:ui-boundary            the check (part of `npm run check:maintainability`)
//   npm run check:ui-boundary -- --list  every way, with one import path
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { cachedImports, EXTENSIONS, pathTo, withoutReason } from "./importGraph.mjs";

const SCRIPTS = path.dirname(fileURLToPath(import.meta.url));
const SOURCE = path.resolve(SCRIPTS, "..", "src");
const BASELINE = path.join(SCRIPTS, "ui-boundary-baseline.json");

/** What reusable UI may not reach: product flows above it, and the server client. */
const isFlow = (relative) =>
  /^(features|projects|shell|app|session)\//.test(relative) || relative === "api/http/httpClient.ts";

function moduleFiles(folder) {
  return fs.readdirSync(folder, { withFileTypes: true }).flatMap((entry) => {
    const file = path.join(folder, entry.name);
    if (entry.isDirectory()) return moduleFiles(file);
    return EXTENSIONS.includes(path.extname(file)) && !/\.test\.tsx?$/.test(file) ? [file] : [];
  });
}

/**
 * Each way reusable UI reaches a flow, as the edge where a ui/ module loads one outside ui/
 * (`from`, `to`) and the edge that arrives at the flow (`importer`, `target`), with one path.
 * Every module a file can load counts, lazy imports included. A ui/ module on the way is a start
 * of its own, so each way is named once; the search stops at a flow.
 */
export function uiCrossings(sourceRoot = SOURCE) {
  const relative = (file) => path.relative(sourceRoot, file).split(path.sep).join("/");
  const inUi = (file) => relative(file).startsWith("ui/");
  const importsOf = cachedImports({ lazy: true });
  const arrivals = new Map();
  const arrivalsFrom = (start) => {
    if (!arrivals.has(start)) {
      const previous = new Map([[start, null]]);
      const queue = isFlow(relative(start)) ? [] : [start];
      const found = queue.length === 0 ? [{ importer: null, target: start, files: [start] }] : [];
      while (queue.length > 0) {
        const file = queue.shift();
        for (const next of importsOf(file)) {
          if (inUi(next)) continue;
          if (isFlow(relative(next)))
            found.push({ importer: file, target: next, files: [...pathTo(previous, file), next] });
          else if (!previous.has(next)) {
            previous.set(next, file);
            queue.push(next);
          }
        }
      }
      arrivals.set(start, found);
    }
    return arrivals.get(start);
  };
  const ways = new Map();
  for (const file of moduleFiles(path.join(sourceRoot, "ui"))) {
    for (const next of importsOf(file).filter((each) => !inUi(each))) {
      for (const { importer, target, files } of arrivalsFrom(next)) {
        const way = {
          from: relative(file),
          to: relative(next),
          importer: relative(importer ?? file),
          target: relative(target),
          path: [file, ...files].map(relative),
        };
        ways.set(key(way), way);
      }
    }
  }
  return [...ways.values()];
}

const key = (way) => [way.from, way.to, way.importer, way.target].join(" -> ");

/** What fails against `baseline`: ways it doesn't list, and entries no way matches. */
export function compareWithBaseline(ways, baseline) {
  const listed = new Set(baseline.map(key));
  const found = new Set(ways.map(key));
  return {
    unlisted: ways.filter((way) => !listed.has(key(way))),
    stale: baseline.filter((entry) => !found.has(key(entry))),
  };
}

function main() {
  const ways = uiCrossings();
  if (process.argv.includes("--list")) {
    for (const way of ways) console.log(way.path.join("\n  -> "));
    return;
  }
  const baseline = JSON.parse(fs.readFileSync(BASELINE, "utf8"));
  const missingReason = withoutReason(baseline);
  const { unlisted, stale } = compareWithBaseline(ways, baseline);
  for (const way of unlisted) {
    console.error(
      `check-ui-boundary: reusable UI now leads to a product flow:\n  ${way.path.join("\n  -> ")}\nLet the app supply it (app/WorkingAppRemedies.tsx), or move the part to the feature that owns the flow.`,
    );
  }
  for (const entry of stale)
    console.error(
      `check-ui-boundary: the baseline lists ${key(entry)}, which no longer leads to a flow; remove it (the baseline only shrinks).`,
    );
  for (const entry of missingReason)
    console.error(`check-ui-boundary: the baseline entry ${key(entry)} gives no reason.`);
  if (unlisted.length > 0 || stale.length > 0 || missingReason.length > 0) process.exit(1);
  console.log(`check-ui-boundary: reusable UI leads to no product flow beyond the ${String(baseline.length)} listed.`);
}

if (process.argv[1] === fileURLToPath(import.meta.url)) main();

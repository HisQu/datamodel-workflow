#!/usr/bin/env node
// Import loops between features through their public entry files (DR-A-08's `features/X/index.ts`).
// Loading one entry evaluates every module its value imports reach; when that reaches another
// feature's entry and that one leads back, which module runs first depends on who is imported
// first. A test that mocks one of them over its real exports then hands the code under test the
// real module (28 Nov: search -> sources -> chatReferences -> threads -> search hid
// DocumentWithAdditions.test.ts's stand-in), and a module-level value read in the loop is unset.
//
// An entry leads to another when its value imports reach that entry without passing a third one
// (`import type` and `export type` are dropped at build, a lazy `import()` runs later; an inline
// `type` binding still loads its module under verbatimModuleSyntax). Entries that lead to each
// other, directly or round, form one loop.
//
// `entry-cycles-baseline.json` lists today's loops, each with its reason; it only shrinks
// (AGENTS.md, ratchet-baselines). A loop that isn't listed fails, and so does an entry that no
// longer matches a loop exactly (a loop that shrank or split): update it.
//
//   npm run check:entry-cycles            the check (part of `npm run check`)
//   npm run check:entry-cycles -- --list  every loop, with one import path round it
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import ts from "typescript";

const SCRIPTS = path.dirname(fileURLToPath(import.meta.url));
const SOURCE = path.resolve(SCRIPTS, "..", "src");
const BASELINE = path.join(SCRIPTS, "entry-cycles-baseline.json");
const EXTENSIONS = [".ts", ".tsx"];

/** The relative modules a file loads when it is evaluated. */
function valueImports(file) {
  const source = ts.createSourceFile(file, fs.readFileSync(file, "utf8"), ts.ScriptTarget.Latest, false);
  const found = [];
  for (const statement of source.statements) {
    const typeOnly = ts.isImportDeclaration(statement) ? statement.importClause?.isTypeOnly === true
      : ts.isExportDeclaration(statement) ? statement.isTypeOnly : null;
    if (typeOnly !== false || statement.moduleSpecifier === undefined || !ts.isStringLiteral(statement.moduleSpecifier)) continue;
    const resolved = resolveModule(path.dirname(file), statement.moduleSpecifier.text);
    if (resolved !== null) found.push(resolved);
  }
  return found;
}

function resolveModule(directory, specifier) {
  if (!specifier.startsWith(".")) return null;
  const base = path.resolve(directory, specifier);
  const candidates = [base, ...EXTENSIONS.map((extension) => base + extension), ...EXTENSIONS.map((extension) => path.join(base, `index${extension}`))];
  return candidates.find((candidate) => EXTENSIONS.includes(path.extname(candidate)) && fs.existsSync(candidate) && fs.statSync(candidate).isFile()) ?? null;
}

/** Each feature's entry file, by feature name. */
function featureEntries(sourceRoot) {
  const features = path.join(sourceRoot, "features");
  const entries = new Map();
  for (const entry of fs.readdirSync(features, { withFileTypes: true })) {
    const file = entry.isDirectory() ? EXTENSIONS.map((extension) => path.join(features, entry.name, `index${extension}`)).find((each) => fs.existsSync(each)) : undefined;
    if (file !== undefined) entries.set(entry.name, file);
  }
  return entries;
}

/** The entries `from` leads to, each with the shortest file path to it that passes no third entry. */
function entryLinks(from, entries, importsOf) {
  const featureOf = new Map([...entries].map(([feature, file]) => [file, feature]));
  const previous = new Map([[from, null]]);
  const queue = [from];
  const links = new Map();
  while (queue.length > 0) {
    const file = queue.shift();
    for (const next of importsOf(file)) {
      const feature = featureOf.get(next);
      if (feature !== undefined) {
        if (!links.has(feature)) links.set(feature, [...pathTo(previous, file), next]);
        continue;
      }
      if (!previous.has(next)) { previous.set(next, file); queue.push(next); }
    }
  }
  return links;
}

function pathTo(previous, file) {
  const files = [];
  for (let at = file; at !== null; at = previous.get(at)) files.unshift(at);
  return files;
}

/** Strongly connected entries (Tarjan), each loop with one file path round it. */
export function entryCycles(sourceRoot = SOURCE) {
  const entries = featureEntries(sourceRoot);
  const cache = new Map();
  const importsOf = (file) => { if (!cache.has(file)) cache.set(file, valueImports(file)); return cache.get(file); };
  const links = new Map([...entries].map(([feature, file]) => [feature, entryLinks(file, entries, importsOf)]));
  const index = new Map(), low = new Map(), stack = [], onStack = new Set(), components = [];
  const visit = (feature) => {
    index.set(feature, index.size); low.set(feature, index.get(feature)); stack.push(feature); onStack.add(feature);
    for (const next of links.get(feature).keys()) {
      if (!index.has(next)) { visit(next); low.set(feature, Math.min(low.get(feature), low.get(next))); }
      else if (onStack.has(next)) low.set(feature, Math.min(low.get(feature), index.get(next)));
    }
    if (low.get(feature) !== index.get(feature)) return;
    const component = [];
    let member;
    do { member = stack.pop(); onStack.delete(member); component.push(member); } while (member !== feature);
    if (component.length > 1 || links.get(feature).has(feature)) components.push(component.sort());
  };
  for (const feature of [...entries.keys()].sort()) if (!index.has(feature)) visit(feature);
  const relative = (file) => path.relative(sourceRoot, file).split(path.sep).join("/");
  return components.map((features) => ({ features, path: loopPath(features, links).map(relative) }));
}

/** One way round the loop from its first entry, through entries of the loop only. */
function loopPath(features, links) {
  const members = new Set(features);
  const [start] = features;
  const previous = new Map([[start, null]]);
  const queue = [start];
  let last = null;
  while (last === null && queue.length > 0) {
    const feature = queue.shift();
    for (const next of links.get(feature).keys()) {
      if (next === start) { last = feature; break; }
      if (members.has(next) && !previous.has(next)) { previous.set(next, feature); queue.push(next); }
    }
  }
  const round = [...pathTo(previous, last), start];
  return round.slice(1).flatMap((feature, step) => links.get(round[step]).get(feature).slice(step === 0 ? 0 : 1));
}

/** What fails against `baseline`: loops it doesn't list, and entries no loop matches. */
export function compareWithBaseline(cycles, baseline) {
  const key = (features) => [...features].sort().join(" ");
  const listed = new Set(baseline.map((entry) => key(entry.features)));
  const found = new Set(cycles.map((cycle) => key(cycle.features)));
  return {
    unlisted: cycles.filter((cycle) => !listed.has(key(cycle.features))),
    stale: baseline.filter((entry) => !found.has(key(entry.features))),
  };
}

function main() {
  const cycles = entryCycles();
  if (process.argv.includes("--list")) {
    for (const cycle of cycles) console.log(`${cycle.features.join(" ")}\n  ${cycle.path.join("\n  -> ")}`);
    return;
  }
  const baseline = JSON.parse(fs.readFileSync(BASELINE, "utf8"));
  const { unlisted, stale } = compareWithBaseline(cycles, baseline);
  for (const cycle of unlisted) {
    console.error(`check-entry-cycles: a new import loop between the entries of ${cycle.features.join(", ")}:\n  ${cycle.path.join("\n  -> ")}\nImport the leaf module the loop needs from a lower owner (shared/, api/, ui/), or let the host pass it down.`);
  }
  for (const entry of stale) {
    console.error(`check-entry-cycles: the baseline lists a loop of ${entry.features.join(", ")} that no longer exists as listed; shrink or remove it (npm run check:entry-cycles -- --list).`);
  }
  if (unlisted.length > 0 || stale.length > 0) process.exit(1);
  console.log(`check-entry-cycles: no import loop between feature entries beyond the ${String(baseline.length)} listed.`);
}

if (process.argv[1] === fileURLToPath(import.meta.url)) main();

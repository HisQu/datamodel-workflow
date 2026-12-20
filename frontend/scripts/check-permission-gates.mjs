#!/usr/bin/env node
// Where the web decides from a permission itself instead of showing the server's decision
// (accounts.md GS-8, redesign R3-5): a control takes the decision through `requires` (AppButton,
// ToggleSwitch, a PageNav page) or BlockedState shows it, so the person sees why and can ask.
// What still reads a decision as a plain yes or no, `isAllowed(…)`, and the old gates
// (`permittedActions`, `permitted.has(…)`, `sessionPermits(…)`, `chosenProjectPermits(…)`) are
// counted per file.
//
// `permission-gates-baseline.json` lists the counts allowed today, each with its reason; it only
// shrinks (AGENTS.md, ratchet-baselines). A file with more than its entry fails, and so does an
// entry whose file now has fewer: lower or remove it. Tests, the decisions' own module and the
// test fixtures are not read.
//
//   npm run check:permission-gates            the check (part of `just check-web`)
//   npm run check:permission-gates -- --list  every gate, by file
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const SCRIPTS = path.dirname(fileURLToPath(import.meta.url));
const SOURCE = path.resolve(SCRIPTS, "..", "src");
const BASELINE = path.join(SCRIPTS, "permission-gates-baseline.json");
const OWNERS = new Set(["api/access/decisions.ts", "api/access/decisionFixtures.ts"]);
// `permittedActions` as a name, not the module `api/permittedActions` that types the actions.
const GATES = /\bisAllowed\(|(?<![\w/])permittedActions\b|\bpermitted\.has\(|\b(?:session|chosenProject)Permits\(/g;

/** Every source file under `src/`, as a path relative to it with forward slashes. */
function sourceFiles(directory = SOURCE) {
  return fs.readdirSync(directory, { withFileTypes: true }).flatMap((entry) => {
    const full = path.join(directory, entry.name);
    if (entry.isDirectory()) return entry.name === "generated" ? [] : sourceFiles(full);
    return /\.(ts|tsx)$/.test(entry.name) && !/\.test\.tsx?$/.test(entry.name)
      ? [path.relative(SOURCE, full).split(path.sep).join("/")]
      : [];
  });
}

const found = new Map();
for (const file of sourceFiles()) {
  if (OWNERS.has(file)) continue;
  const count = [...fs.readFileSync(path.join(SOURCE, file), "utf8").matchAll(GATES)].length;
  if (count > 0) found.set(file, count);
}
if (process.argv.includes("--list")) {
  for (const [file, count] of found) console.log(`${String(count).padStart(3)}  ${file}`);
}

const problems = [];
const baseline = JSON.parse(fs.readFileSync(BASELINE, "utf8"));
for (const [file, entry] of Object.entries(baseline)) {
  const { count, reason } = entry ?? {};
  if (!Number.isInteger(count) || count < 1 || typeof reason !== "string" || reason.trim() === "") {
    problems.push(`${file}: a baseline entry needs a whole count of at least 1 and a reason.`);
  }
  const now = found.get(file) ?? 0;
  if (Number.isInteger(count) && now < count)
    problems.push(`${file}: ${now} permission gates now, baseline ${count}. Lower or remove its entry.`);
}
for (const [file, count] of found) {
  const allowed = baseline[file]?.count ?? 0;
  if (count > allowed) {
    problems.push(
      `${file}: ${count} permission gates (baseline ${allowed}). Give the control the decision (\`requires\`) or show it with BlockedState.`,
    );
  }
}
if (problems.length > 0) {
  console.error(problems.join("\n"));
  process.exit(1);
}
const total = [...found.values()].reduce((sum, count) => sum + count, 0);
console.log(`Permission gates: ${total} in ${found.size} files, all in the baseline.`);

#!/usr/bin/env node
// The project is part of the address (Q-37, decided 20 Oct): every working route names its project,
// `/p/<project>/…`, so nothing that names a place depends on a project chosen elsewhere.
//
// 1. Every route says where it lives in `ROUTE_SCOPES` (`src/shared/routing/routeScopes.ts`; the compiler
//    holds it complete, and the work tabs' route tables are derived from it). A route outside every
//    project needs its entry, with its reason, in
//    `project-routes-baseline.json`: a new route outside the projects fails until someone states why.
//    An entry whose route is gone or now in a project fails too: remove it (the list only shrinks
//    by itself; AGENTS.md, ratchet-baselines).
// 2. The project last worked in is kept in one place: only `projects/lastProject.ts` names its
//    storage key, and only `ProjectProvider` (from the tab worked in) writes it.
//
//   npm run check:project-routes   the check (part of `npm run check:maintainability`)
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const SCRIPTS = path.dirname(fileURLToPath(import.meta.url));
const SOURCE = path.resolve(SCRIPTS, "..", "src");
const BASELINE = path.join(SCRIPTS, "project-routes-baseline.json");
const ROUTE_SCOPES = path.join(SOURCE, "shared", "routing", "routeScopes.ts");
const LAST_PROJECT_OWNER = "projects/lastProject.ts";
const LAST_PROJECT_WRITER = "projects/ProjectProvider.tsx";

/** Every source file under `src/` but tests, as a path relative to it with forward slashes. */
function sourceFiles(directory = SOURCE) {
  return fs.readdirSync(directory, { withFileTypes: true }).flatMap((entry) => {
    const full = path.join(directory, entry.name);
    if (entry.isDirectory()) return entry.name === "generated" ? [] : sourceFiles(full);
    return /\.(ts|tsx)$/.test(entry.name) && !/\.test\.tsx?$/.test(entry.name)
      ? [path.relative(SOURCE, full).split(path.sep).join("/")]
      : [];
  });
}

/** The routes `ROUTE_SCOPES` puts outside every project. */
function outsideRoutes() {
  const text = fs.readFileSync(ROUTE_SCOPES, "utf8");
  const block = /export const ROUTE_SCOPES[^{]*\{([\s\S]*?)\n\};/.exec(text);
  if (block === null) throw new Error(`ROUTE_SCOPES not found in ${ROUTE_SCOPES}`);
  return [...block[1].matchAll(/^\s*(\w+):\s*"outside",/gm)].map(([, key]) => key);
}

const problems = [];
const baseline = JSON.parse(fs.readFileSync(BASELINE, "utf8"));
const outside = new Set(outsideRoutes());
for (const key of outside) {
  const reason = baseline[key]?.reason;
  if (typeof reason !== "string" || reason.trim() === "") {
    problems.push(
      `${key}: a route outside every project; give it a project (ROUTE_SCOPES "section" or a thing), or its reason in project-routes-baseline.json`,
    );
  }
}
for (const key of Object.keys(baseline)) {
  if (!outside.has(key))
    problems.push(
      `${key}: listed in project-routes-baseline.json, but no route outside the projects has that name now; remove the entry`,
    );
}

for (const file of sourceFiles()) {
  const text = fs.readFileSync(path.join(SOURCE, file), "utf8");
  if (file !== LAST_PROJECT_OWNER && text.includes("dmw.selectedProject")) {
    problems.push(`${file}: names the last project's storage key; read it through projects/lastProject.ts`);
  }
  if (file !== LAST_PROJECT_OWNER && file !== LAST_PROJECT_WRITER && /\brememberLastProject\(/.test(text)) {
    problems.push(
      `${file}: writes the project last worked in; only ProjectProvider keeps it, from the tab worked in (Q-37)`,
    );
  }
}

if (problems.length > 0) {
  console.error(`check-project-routes: ${problems.length} problem(s)`);
  for (const problem of problems) console.error(`  ${problem}`);
  process.exit(1);
}
console.log(
  `check-project-routes: every route names its project but ${outside.size} pages outside every project, each with its reason; one writer of the last project`,
);

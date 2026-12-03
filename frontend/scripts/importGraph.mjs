// The web app's eager import graph, as the build evaluates it, for the checks that read it
// (check-entry-cycles.mjs, check-ui-boundary.mjs), and the rule their baselines share.
// `import type` and `export type` are dropped at build and a lazy `import()` runs later, so
// neither is an edge; an inline `type` binding still loads its module under
// verbatimModuleSyntax, so it is one.
import fs from "node:fs";
import path from "node:path";
import ts from "typescript";

export const EXTENSIONS = [".ts", ".tsx"];

/** The relative modules a file loads when it is evaluated. */
export function valueImports(file) {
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

/** `valueImports`, read once per file. */
export function cachedImports() {
  const cache = new Map();
  return (file) => { if (!cache.has(file)) cache.set(file, valueImports(file)); return cache.get(file); };
}

/** The files on the way from the search's start to `file`, from a map of each file to the one it was reached from. */
export function pathTo(previous, file) {
  const files = [];
  for (let at = file; at !== null; at = previous.get(at)) files.unshift(at);
  return files;
}

/** The baseline entries that give no reason: each must say why it is allowed (AGENTS.md, ratchet-baselines). */
export function withoutReason(baseline) {
  return baseline.filter((entry) => typeof entry.reason !== "string" || entry.reason.trim() === "");
}

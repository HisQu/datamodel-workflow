// The web app's eager import graph, as the build evaluates it, for the checks that read it
// (check-entry-cycles.mjs, check-ui-boundary.mjs), and the rule their baselines share.
// `import type` and `export type` are dropped at build, so neither is an edge; an inline `type`
// binding still loads its module under verbatimModuleSyntax, so it is one. A literal lazy
// `import()` runs later: an edge only where a check asks for every module a file can load.
import fs from "node:fs";
import path from "node:path";
import ts from "typescript";

export const EXTENSIONS = [".ts", ".tsx"];

/** The relative modules a file loads when it is evaluated, and with `lazy` those its literal `import()`s load later. */
export function valueImports(file, { lazy = false } = {}) {
  const source = ts.createSourceFile(file, fs.readFileSync(file, "utf8"), ts.ScriptTarget.Latest, false);
  const specifiers = [];
  for (const statement of source.statements) {
    const typeOnly = ts.isImportDeclaration(statement)
      ? statement.importClause?.isTypeOnly === true
      : ts.isExportDeclaration(statement)
        ? statement.isTypeOnly
        : null;
    if (typeOnly === false && statement.moduleSpecifier !== undefined && ts.isStringLiteral(statement.moduleSpecifier))
      specifiers.push(statement.moduleSpecifier.text);
  }
  const visit = (node) => {
    if (
      ts.isCallExpression(node) &&
      node.expression.kind === ts.SyntaxKind.ImportKeyword &&
      node.arguments[0] !== undefined &&
      ts.isStringLiteralLike(node.arguments[0])
    )
      specifiers.push(node.arguments[0].text);
    ts.forEachChild(node, visit);
  };
  if (lazy) visit(source);
  return specifiers
    .map((specifier) => resolveModule(path.dirname(file), specifier))
    .filter((resolved) => resolved !== null);
}

function resolveModule(directory, specifier) {
  if (!specifier.startsWith(".")) return null;
  // TypeScript resolves "./x.js" to x.ts or x.tsx.
  const base = path.resolve(directory, specifier.endsWith(".js") ? specifier.slice(0, -3) : specifier);
  const candidates = [
    path.resolve(directory, specifier),
    ...EXTENSIONS.map((extension) => base + extension),
    ...EXTENSIONS.map((extension) => path.join(base, `index${extension}`)),
  ];
  return (
    candidates.find(
      (candidate) =>
        EXTENSIONS.includes(path.extname(candidate)) && fs.existsSync(candidate) && fs.statSync(candidate).isFile(),
    ) ?? null
  );
}

/** `valueImports` with `options`, read once per file. */
export function cachedImports(options) {
  const cache = new Map();
  return (file) => {
    if (!cache.has(file)) cache.set(file, valueImports(file, options));
    return cache.get(file);
  };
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

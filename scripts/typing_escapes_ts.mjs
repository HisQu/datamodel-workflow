// Product typing escapes, promoted from the quality inventory. The Python owner
// supplies its tracked product TS file set on stdin; stdout is only JSON.
import fs from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";

const repository = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
let require = createRequire(path.join(repository, "frontend/package.json"));
let ts;
try { ts = require("typescript"); }
catch {
  require = createRequire(path.join(repository, "connector/package.json"));
  ts = require("typescript");
}
const typeRules = require("@typescript-eslint/eslint-plugin").rules;
const root = process.argv[2];
const files = JSON.parse(fs.readFileSync(0, "utf8"));
const hits = [];
// Plugin membership alone isn't a type rule (e.g. no-require-imports).
const TYPE_RULE = /@typescript-eslint\/(?:no-explicit-any|no-unsafe-[\w-]+|no-non-null-assertion|no-unnecessary-type-assertion|consistent-type-assertions|ban-ts-comment|no-unnecessary-type-parameters|restrict-template-expressions|strict-boolean-expressions|no-misused-promises|no-floating-promises)$/;

for (const file of files) {
  const text = fs.readFileSync(path.join(root, file), "utf8");
  const source = ts.createSourceFile(file, text, ts.ScriptTarget.Latest, true);
  if (source.parseDiagnostics.length) throw new Error(`Cannot parse ${file}`);
  const record = (symbol, kind) => hits.push({ path: file, symbol, kind });
  const seen = new Set();
  const comment = (range, symbol) => {
    if (seen.has(range.pos)) return;
    seen.add(range.pos);
    if (ts.isJsxText(ts.getTokenAtPosition(source, range.pos))) return;
    const body = text.slice(range.pos, range.end);
    if (/@ts-(expect-error|ignore|nocheck)\b/.test(body)) record(symbol, "ts-directive");
    const disable = body.match(/eslint-disable(?:-next-line|-line)?\b(.*)/s);
    if (disable) {
      const rules = disable[1].split("--")[0].split(/[\s,]+/).filter(r => r && !r.startsWith("*"));
      if (!rules.length || rules.some(r => TYPE_RULE.test(r) || (r.startsWith("@typescript-eslint/")
          && typeRules[r.split("/")[1]]?.meta.docs.requiresTypeChecking))) record(symbol, "eslint-type-disable");
    }
  };
  const visit = (node, symbol) => {
    if ((ts.isFunctionDeclaration(node) || ts.isClassDeclaration(node) || ts.isMethodDeclaration(node)
         || ts.isVariableDeclaration(node) || ts.isTypeAliasDeclaration(node)
         || ts.isInterfaceDeclaration(node) || ts.isPropertyDeclaration(node)) && node.name) {
      const name = node.name.getText(source);
      symbol = symbol === "<module>" ? name : `${symbol}.${name}`;
    }
    for (const range of ts.getLeadingCommentRanges(text, node.pos) ?? []) comment(range, symbol);
    for (const range of ts.getTrailingCommentRanges(text, node.end) ?? []) comment(range, symbol);
    if (node.kind === ts.SyntaxKind.AnyKeyword) record(symbol, "any-type");
    if (ts.isNonNullExpression(node)) record(symbol, "non-null");
    if (ts.isAsExpression(node)) {
      let operand = node.expression;
      while (ts.isParenthesizedExpression(operand)) operand = operand.expression;
      if (ts.isAsExpression(operand) && operand.type.kind === ts.SyntaxKind.UnknownKeyword)
        record(symbol, "as-unknown-as");
    }
    // Tokens also carry comments inside otherwise empty blocks.
    for (const child of node.getChildren(source)) visit(child, symbol);
  };
  visit(source, "<module>");
}
process.stdout.write(JSON.stringify(hits));

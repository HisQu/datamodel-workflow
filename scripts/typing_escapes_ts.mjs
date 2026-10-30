// Product as-unknown-as escapes; ESLint owns the other TS escape kinds. The Python owner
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
  try { ts = require("typescript"); }
  catch (error) {
    if (error.code !== "MODULE_NOT_FOUND") throw error;
    process.exit(2);
  }
}
const root = process.argv[2];
const files = JSON.parse(fs.readFileSync(0, "utf8"));
const hits = [];

for (const file of files) {
  const text = fs.readFileSync(path.join(root, file), "utf8");
  const source = ts.createSourceFile(file, text, ts.ScriptTarget.Latest, true);
  if (source.parseDiagnostics.length) throw new Error(`Cannot parse ${file}`);
  const visit = (node, symbol) => {
    if ((ts.isFunctionDeclaration(node) || ts.isClassDeclaration(node) || ts.isMethodDeclaration(node)
         || ts.isVariableDeclaration(node) || ts.isTypeAliasDeclaration(node)
         || ts.isInterfaceDeclaration(node) || ts.isPropertyDeclaration(node)) && node.name) {
      const name = node.name.getText(source);
      symbol = symbol === "<module>" ? name : `${symbol}.${name}`;
    }
    if (ts.isAsExpression(node)) {
      let operand = node.expression;
      while (ts.isParenthesizedExpression(operand)) operand = operand.expression;
      if (ts.isAsExpression(operand) && operand.type.kind === ts.SyntaxKind.UnknownKeyword)
        hits.push({ path: file, symbol, kind: "as-unknown-as" });
    }
    ts.forEachChild(node, child => visit(child, symbol));
  };
  visit(source, "<module>");
}
process.stdout.write(JSON.stringify(hits));

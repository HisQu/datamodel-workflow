// Read test timer syntax through the installed TypeScript compiler.
import fs from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";

const repository = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
let require = createRequire(path.join(repository, "frontend/package.json"));
let ts;
try {
  ts = require("typescript");
} catch {
  require = createRequire(path.join(repository, "connector/package.json"));
  ts = require("typescript");
}
const root = process.argv[2];
const hits = [];
for (const file of JSON.parse(fs.readFileSync(0, "utf8"))) {
  const source = ts.createSourceFile(
    file, fs.readFileSync(path.join(root, file), "utf8"), ts.ScriptTarget.Latest, true
  );
  if (source.parseDiagnostics.length) throw new Error(`Cannot parse ${file}`);
  const visit = (node, symbol) => {
    if (ts.isFunctionLike(node)) {
      let name = node.name?.getText(source);
      const parent = node.parent;
      if (!name && ts.isCallExpression(parent)) {
        const label = parent.arguments.find(arg => ts.isStringLiteral(arg));
        name = label ? label.text : parent.expression.getText(source);
      }
      if (!name && ts.isVariableDeclaration(parent)) name = parent.name.getText(source);
      symbol = name ? (symbol === "<module>" ? name : `${symbol}.${name}`) : symbol;
    }
    if (ts.isCallExpression(node)
        && (node.expression.getText(source) === "setTimeout"
            || node.expression.getText(source) === "globalThis.setTimeout"
            || node.expression.getText(source) === "window.setTimeout")) {
      const delay = node.arguments[1];
      if (delay && !(ts.isNumericLiteral(delay) && Number(delay.text) < 100))
        hits.push({ path: file, symbol });
    }
    ts.forEachChild(node, child => visit(child, symbol));
  };
  visit(source, "<module>");
}
process.stdout.write(JSON.stringify(hits));

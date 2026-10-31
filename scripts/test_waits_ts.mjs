// Read test timer syntax through the installed TypeScript compiler.
import { sources, ts } from "./typescript_reader.mjs";

const hits = [];
for (const { file, source } of sources()) {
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

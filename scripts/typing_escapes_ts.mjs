// Product as-unknown-as escapes; ESLint owns the other TS escape kinds. The Python owner
// supplies its tracked product TS file set on stdin; stdout is only JSON.
import { sources, ts } from "./typescript_reader.mjs";

const hits = [];
for (const { file, source } of sources()) {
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

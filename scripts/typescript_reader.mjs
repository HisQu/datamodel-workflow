// One compiler loader and parser for the tracked TypeScript paths supplied on stdin.
import fs from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";

const repository = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
let require = createRequire(path.join(repository, "frontend/package.json"));
let compiler;
try {
  compiler = require("typescript");
} catch (error) {
  if (error.code !== "MODULE_NOT_FOUND") throw error;
  require = createRequire(path.join(repository, "connector/package.json"));
  try {
    compiler = require("typescript");
  } catch (error) {
    if (error.code !== "MODULE_NOT_FOUND") throw error;
    process.exit(2);
  }
}
export const ts = compiler;

export function* sources() {
  const root = process.argv[2];
  for (const file of JSON.parse(fs.readFileSync(0, "utf8"))) {
    const text = fs.readFileSync(path.join(root, file), "utf8");
    const source = ts.createSourceFile(file, text, ts.ScriptTarget.Latest, true);
    if (source.parseDiagnostics.length) throw new Error(`Cannot parse ${file}`);
    yield { file, source };
  }
}

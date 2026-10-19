#!/usr/bin/env node
// Keeps source files small and modular (AGENTS.md, "Code organisation"): warns above
// FILE_WARN_LINES and fails above FILE_FAIL_LINES lines. Both can be set in the environment.
// Generated code (src/api/generated, from the server's OpenAPI document) is not checked.
const fs = require("node:fs");
const path = require("node:path");

const PROJECT_DIR = path.resolve(__dirname, "..");
const SOURCE_DIR = path.join(PROJECT_DIR, "src");
const GENERATED_DIR = path.join(SOURCE_DIR, "api", "generated");
const warnLines = Number(process.env.FILE_WARN_LINES || 400);
const failLines = Number(process.env.FILE_FAIL_LINES || 500);

function walk(dir) {
  return fs.readdirSync(dir, { withFileTypes: true }).flatMap((entry) => {
    const fullPath = path.join(dir, entry.name);
    if (entry.isDirectory()) {
      return fullPath === GENERATED_DIR ? [] : walk(fullPath);
    }
    return /\.(ts|tsx|css)$/.test(entry.name) ? [fullPath] : [];
  });
}

const files = walk(SOURCE_DIR)
  .map((filePath) => ({
    filePath: path.relative(PROJECT_DIR, filePath),
    lines: fs.readFileSync(filePath, "utf8").split(/\r?\n/).length,
  }))
  .sort((left, right) => right.lines - left.lines);

console.log(`File size check (${files.length} files; warn above ${warnLines}, fail above ${failLines} lines)`);
for (const file of files.slice(0, 10)) {
  const marker = file.lines > failLines ? "x" : file.lines > warnLines ? "!" : " ";
  console.log(`${marker} ${String(file.lines).padStart(4)}  ${file.filePath}`);
}

const tooLarge = files.filter((file) => file.lines > failLines);
if (tooLarge.length > 0) {
  console.error(`\n${tooLarge.length} file(s) exceed ${failLines} lines. Split them by concern.`);
  process.exit(1);
}

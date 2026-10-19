#!/usr/bin/env node
// Keeps source files small and modular (AGENTS.md, "Code organisation"): warns above
// FILE_WARN_LINES and fails above FILE_FAIL_LINES lines. Generated types are not checked.
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const projectDirectory = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const checkedDirectories = ["src", "test"].map((name) => path.join(projectDirectory, name));
const generatedDirectoryName = "generated";
const warnLines = Number(process.env.FILE_WARN_LINES || 400);
const failLines = Number(process.env.FILE_FAIL_LINES || 500);

function walk(directory) {
  if (!fs.existsSync(directory)) return [];
  return fs.readdirSync(directory, { withFileTypes: true }).flatMap((entry) => {
    const fullPath = path.join(directory, entry.name);
    if (entry.isDirectory()) return entry.name === generatedDirectoryName ? [] : walk(fullPath);
    return entry.name.endsWith(".ts") ? [fullPath] : [];
  });
}

const files = checkedDirectories
  .flatMap(walk)
  .map((filePath) => ({
    filePath: path.relative(projectDirectory, filePath),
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

#!/usr/bin/env node
const fs = require("fs");
const path = require("path");

const COMPONENTS_DIR = path.resolve(__dirname, "..", "src", "components");
const warningThreshold = Number(process.env.COMPONENT_WARN_LINES || 450);
const failThreshold = Number(process.env.COMPONENT_FAIL_LINES || 0);

function walk(dir) {
  const entries = fs.readdirSync(dir, { withFileTypes: true });
  let files = [];
  for (const entry of entries) {
    const fullPath = path.join(dir, entry.name);
    if (entry.isDirectory()) {
      files = files.concat(walk(fullPath));
    } else if (entry.isFile() && entry.name.endsWith(".tsx")) {
      files.push(fullPath);
    }
  }
  return files;
}

function countLines(filePath) {
  const content = fs.readFileSync(filePath, "utf8");
  return content
    .split(/\r?\n/)
    .filter((line) => line.trim().length > 0).length;
}

const files = walk(COMPONENTS_DIR)
  .map((filePath) => ({
    filePath,
    lines: countLines(filePath),
  }))
  .sort((left, right) => right.lines - left.lines);

const warned = files.filter((file) => file.lines > warningThreshold);
const exceededHardLimit = failThreshold > 0 ? files.filter((file) => file.lines > failThreshold) : [];

console.log(`Component size check (${files.length} files, non-empty lines)`); // eslint-disable-line no-console
for (const file of files.slice(0, 12)) {
  const relativePath = path.relative(path.resolve(__dirname, ".."), file.filePath);
  const marker = file.lines > warningThreshold ? "!" : " ";
  console.log(`${marker} ${String(file.lines).padStart(4)}  ${relativePath}`); // eslint-disable-line no-console
}

if (warned.length > 0) {
  console.warn( // eslint-disable-line no-console
    `\nWarning: ${warned.length} component file(s) exceed ${warningThreshold} lines.`
  );
}

if (exceededHardLimit.length > 0) {
  console.error( // eslint-disable-line no-console
    `\nError: ${exceededHardLimit.length} component file(s) exceed hard limit ${failThreshold} lines.`
  );
  process.exit(1);
}

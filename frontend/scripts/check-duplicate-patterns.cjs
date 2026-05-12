#!/usr/bin/env node
const fs = require("fs");
const path = require("path");

const COMPONENTS_DIR = path.resolve(__dirname, "..", "src", "components");
const MIN_PATTERN_LENGTH = 36;
const MIN_DUPLICATE_COUNT = 3;

function walk(dir) {
  const entries = fs.readdirSync(dir, { withFileTypes: true });
  let files = [];
  for (const entry of entries) {
    const fullPath = path.join(dir, entry.name);
    if (entry.isDirectory()) {
      files = files.concat(walk(fullPath));
    } else if (entry.isFile() && (entry.name.endsWith(".tsx") || entry.name.endsWith(".ts"))) {
      files.push(fullPath);
    }
  }
  return files;
}

function normalizePattern(input) {
  return input.replace(/\s+/g, " ").trim();
}

const patternUsage = new Map();

for (const filePath of walk(COMPONENTS_DIR)) {
  const content = fs.readFileSync(filePath, "utf8");
  const classMatches = content.match(/className="[^"]+"/g) || [];
  for (const match of classMatches) {
    const value = normalizePattern(match.slice('className="'.length, -1));
    if (value.length < MIN_PATTERN_LENGTH) {
      continue;
    }
    const usage = patternUsage.get(value) || [];
    usage.push(path.relative(path.resolve(__dirname, ".."), filePath));
    patternUsage.set(value, usage);
  }
}

const duplicates = Array.from(patternUsage.entries())
  .map(([pattern, files]) => ({ pattern, files, count: files.length }))
  .filter((entry) => entry.count >= MIN_DUPLICATE_COUNT)
  .sort((left, right) => right.count - left.count);

console.log("Duplicate pattern check"); // eslint-disable-line no-console
if (duplicates.length === 0) {
  console.log("No duplicated className patterns above threshold found."); // eslint-disable-line no-console
  process.exit(0);
}

for (const entry of duplicates.slice(0, 12)) {
  const uniqueFiles = Array.from(new Set(entry.files));
  console.log(`\n(${entry.count}x) "${entry.pattern}"`); // eslint-disable-line no-console
  console.log(`  files: ${uniqueFiles.slice(0, 5).join(", ")}`); // eslint-disable-line no-console
}

console.warn( // eslint-disable-line no-console
  `\nDetected ${duplicates.length} repeated UI patterns. Review top entries for extraction opportunities.`
);


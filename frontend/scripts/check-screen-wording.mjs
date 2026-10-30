#!/usr/bin/env node
// Landing stock phrases only: quality-inventory B3, 0/6 observed false positives per language.
// Other wording needs editorial review; Help's "Get started" is legitimate navigation.
// Baseline entries only shrink, as in check-model-wording.mjs; no regeneration option.
import fs from "node:fs";
import { fileURLToPath } from "node:url";
import { readLocale } from "./localeTexts.mjs";

const BASELINE = fileURLToPath(new URL("./screen-wording-baseline.json", import.meta.url));
const RULE = "E-stock-narrow";
const PATTERNS = {
  en: /^(?:Ready to start\?|Get started|Learn more|Turn documents into structured knowledge)$|\b(?:shared, versioned environment|agents that help at every step)\b/i,
  de: /^(?:Bereit\?|Jetzt starten|Mehr erfahren|Aus Dokumenten strukturiertes Wissen machen)$|\b(?:gemeinsamen, versionierten Umgebung|Agenten bei jedem Schritt)\b/iu,
};
// Owner labels: sources/johannes-intent-2026-10-27-frontend.md:139,624; intent-map IM-SHELL.
// The same seven keys in both languages are the inventory's 14 explicit keepers.
const OWNER_KEYS = new Set([
  "ontologyViewer.title", "reviews.collaboration.inbox.sections.waitingForMe.title",
  "sections.ontology", "sections.threads", "sections.workflows",
  "threads.status.input.label", "threads.stepStates.input",
]);
const STRUCTURE = [
  /\{\{[^}]*\}\}/g, /<\/?[\w-]+\s*\/?>/g, /`[^`]*`/g,
  /\]\([^)]*\)/g, /\{#[\w-]+\}/g,
];

const found = new Map();
for (const [language, pattern] of Object.entries(PATTERNS)) {
  for (const [key, text] of readLocale(language)) {
    if (!key.startsWith("landing.") || OWNER_KEYS.has(key)) continue;
    const wording = STRUCTURE.reduce((value, part) => value.replace(part, " "), text).replace(/\s+/g, " ").trim();
    // Inventory units are texts containing a match, not matched words.
    if (pattern.test(wording)) found.set(`${language} ${key} ${RULE}`, { count: 1, text });
  }
}
if (process.argv.includes("--list")) {
  for (const [id, { text }] of found) console.log(`${id}\n  ${text}`);
}
const baseline = JSON.parse(fs.readFileSync(BASELINE, "utf8"));
const problems = [];
for (const [id, entry] of Object.entries(baseline)) {
  const { count, reason } = entry ?? {};
  if (!Number.isInteger(count) || count < 1 || typeof reason !== "string" || reason.trim() === "") {
    problems.push(`${id}: a baseline entry needs a whole count of at least 1 and a reason.`);
  }
}
for (const [id, { count }] of found) {
  const allowed = baseline[id]?.count ?? 0;
  if (count > allowed) problems.push(`${id}: stock phrase (baseline ${allowed}). Name the task or cut the text.`);
}
for (const [id, entry] of Object.entries(baseline)) {
  const now = found.get(id)?.count ?? 0;
  if (Number.isInteger(entry?.count) && now < entry.count) {
    problems.push(`${id}: ${now} now, baseline ${entry.count}. Lower or remove its entry.`);
  }
}
if (problems.length > 0) {
  console.error(problems.join("\n"));
  process.exit(1);
}
console.log(`Screen wording: ${found.size} stock-phrase texts, all in the baseline.`);

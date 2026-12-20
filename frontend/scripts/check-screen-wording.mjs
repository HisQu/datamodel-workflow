#!/usr/bin/env node
// Landing stock phrases (quality-inventory B3), retired screen names, and DMW's copy rules for every catalogue
// (copyRules.mjs). Other wording needs editorial review; Help's "Get started" is legitimate navigation.
// Baseline entries only shrink, as in check-model-wording.mjs; no regeneration option.
import fs from "node:fs";
import { fileURLToPath } from "node:url";
import { COPY_REMEDIES, copyRuleFindings } from "./copyRules.mjs";
import { readLocale } from "./localeTexts.mjs";

const BASELINE = fileURLToPath(new URL("./screen-wording-baseline.json", import.meta.url));
const RULE = "E-stock-narrow";
// Names the screen and help no longer say, with no baseline; identifiers keep them (F129).
const RETIRED_NAMES = [
  // Both also inside German compounds, such as Threadverlauf or Unter-Workflow.
  { rule: "E-thread-name", pattern: /thread/i, use: "Run or Durchlauf (ADR-0041)" },
  { rule: "E-workflow-name", pattern: /workflow/i, use: "process schema or Prozessschema (Johannes, 3 Nov 2026)" },
];
// Product names that hold a retired word and stay as written, case and all ("workflow here is
// correct wording its a name", Johannes, 4 Nov 2026, sources/johannes-intent-2026-10-27-frontend.md).
const PRODUCT_NAMES = [/\bDatamodel Workflow\b/g];
const retiredNames = (wording) => {
  const prose = PRODUCT_NAMES.reduce((value, name) => value.replace(name, " "), wording);
  return RETIRED_NAMES.filter(({ pattern }) => pattern.test(prose));
};
const HELP = fileURLToPath(new URL("../src/features/help/content/", import.meta.url));
const PATTERNS = {
  en: /^(?:Ready to start\?|Get started|Learn more|Turn documents into structured knowledge)$|\b(?:shared, versioned environment|agents that help at every step)\b/i,
  de: /^(?:Bereit\?|Jetzt starten|Mehr erfahren|Aus Dokumenten strukturiertes Wissen machen)$|\b(?:gemeinsamen, versionierten Umgebung|Agenten bei jedem Schritt)\b/iu,
};
// Owner labels: sources/johannes-intent-2026-10-27-frontend.md:139,624; intent-map IM-SHELL.
// The same seven keys in both languages are the inventory's 14 explicit keepers.
const OWNER_KEYS = new Set([
  "ontologyViewer.title",
  "reviews.collaboration.inbox.sections.waitingForMe.title",
  "sections.ontology",
  "sections.threads",
  "sections.workflows",
  "threads.status.input.label",
  "threads.stepStates.input",
]);
const STRUCTURE = [
  /\{\{[^}]*\}\}/g,
  /<\/?[\w-]+\s*\/?>/g,
  /`[^`]*`/g,
  /\]\([^)]*\)/g,
  /\{#[\w-]+\}/g,
  /\b[a-z_]+(?:\.[a-z_]+)+\b/gi,
];

const found = new Map();
const problems = [];
const helpTexts = [];
for (const [language, pattern] of Object.entries(PATTERNS)) {
  for (const [key, text] of readLocale(language)) {
    const wording = STRUCTURE.reduce((value, part) => value.replace(part, " "), text)
      .replace(/\s+/g, " ")
      .trim();
    for (const { rule, use } of retiredNames(wording)) {
      problems.push(`${language} ${key} ${rule}: use ${use}; no baseline allowed.`);
    }
    if (!key.startsWith("landing.") || OWNER_KEYS.has(key)) continue;
    // Inventory units are texts containing a match, not matched words.
    if (pattern.test(wording)) found.set(`${language} ${key} ${RULE}`, { count: 1, text });
  }
  for (const file of fs.readdirSync(`${HELP}/${language}`).filter((name) => name.endsWith(".md"))) {
    const text = fs.readFileSync(`${HELP}/${language}/${file}`, "utf8").replace(/```[\s\S]*?```/g, " ");
    helpTexts.push([`${language} help/${file}`, text.replace(/`[^`]*`/g, " ")]);
    const wording = STRUCTURE.reduce((value, part) => value.replace(part, " "), text);
    for (const { rule, use } of retiredNames(wording)) {
      problems.push(`${language} help/${file} ${rule}: use ${use}; no baseline allowed.`);
    }
  }
}
const copy = copyRuleFindings({ helpTexts });
problems.push(...copy.problems);
for (const [id, entry] of copy.found) found.set(id, entry);
if (process.argv.includes("--list")) {
  for (const [id, { text }] of found) console.log(`${id}\n  ${text}`);
}
const baseline = JSON.parse(fs.readFileSync(BASELINE, "utf8"));
for (const [id, entry] of Object.entries(baseline)) {
  const { count, reason } = entry ?? {};
  if (!Number.isInteger(count) || count < 1 || typeof reason !== "string" || reason.trim() === "") {
    problems.push(`${id}: a baseline entry needs a whole count of at least 1 and a reason.`);
  }
}
for (const [id, { count }] of found) {
  const allowed = baseline[id]?.count ?? 0;
  const rule = Object.keys(COPY_REMEDIES).find((name) => id.endsWith(` ${name}`));
  const remedy = rule === undefined ? "stock phrase. Name the task or cut the text" : COPY_REMEDIES[rule];
  if (count > allowed) problems.push(`${id}: ${count} now, baseline ${allowed}: ${remedy}.`);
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
console.log(`Screen wording: ${found.size} findings, all in the baseline; no retired names; the copy rules hold.`);

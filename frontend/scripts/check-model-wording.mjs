#!/usr/bin/env node
// Which UI texts say a bare "model" (rule.dmw-say-which-model, Johannes 2026-10-28): in DMW a
// model can be an LLM, the project's data model or another kind, so the text says which. A
// "model" or "Modell" passes when a qualifier stands right before it ("data model", "LLM model",
// "embedding model") or when it ends a German compound ("Datenmodell", "Embedding-Modell");
// a compound it starts is as bare as the word ("Modellversion", "model version").
// Placeholders and markup are structure, not wording, and are not read.
//
// Retired names are refused outright, with the word that replaced them: "data model version" is
// "content version" (D21, DR-B-06), where only the data model is meant "the data model at
// content version …".
//
// It reads the locale texts, the help articles and the seed items' screen texts (their names,
// descriptions, instructions and input labels; `readSeedTexts`). `model-wording-baseline.json`
// lists the bare uses allowed today, each with its count and reason; it only shrinks
// (AGENTS.md, ratchet-baselines). A text with more bare uses than its entry fails, and so
// does an entry whose text now has fewer: lower or remove it.
//
// It reads files only and needs no installed package, so it is a quick static leaf: a builder's
// gate runs it on the PC before it submits anything.
//
//   just check-model-wording         the check (a leaf of `just check-leaves` and the gate)
//   just check-model-wording --list  every bare use, with its text
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { readLocale, readSeedTexts } from "./localeTexts.mjs";

const SCRIPTS = path.dirname(fileURLToPath(import.meta.url));
const HELP = path.resolve(SCRIPTS, "..", "src", "features", "help", "content");
const BASELINE = path.join(SCRIPTS, "model-wording-baseline.json");
const LANGUAGES = ["en", "de"];

const BARE_MODEL = /(?<![\p{L}\p{N}-])(?:models?(?![\p{L}\p{N}])|modell\p{L}*)/giu;
const QUALIFIERS = new Set(["data", "llm", "llms", "ai", "ki", "language", "embedding"]);
/** Retired names, each with the word that replaced it (one name for one thing, W-05). */
const RETIRED = [
  { name: /data model versions?/i, use: "content version" },
  { name: /Datenmodellversion\p{L}*|Version(?:en)? des Datenmodells/iu, use: "Inhaltsversion" },
];
const STRUCTURE = [
  /\{\{[^}]*\}\}/g, // i18next placeholders
  /<\/?[\w-]+\s*\/?>/g, // Trans component tags
  /`[^`]*`/g, // inline code
  /\]\([^)]*\)/g, // link targets
  /\{#[\w-]+\}/g, // heading anchors
];

/** Each bare model word in `text`, with the words around it. */
function bareModelUses(text) {
  const wording = STRUCTURE.reduce((current, pattern) => current.replace(pattern, " "), text).replace(/\s+/g, " ");
  return [...wording.matchAll(BARE_MODEL)]
    .filter((match) => {
      // The qualifier stands right before the word, in the same phrase ("data model", "**Data model**").
      const before = wording
        .slice(0, match.index)
        .match(/(\p{L}+)\**\s+\**$/u)?.[1]
        ?.toLowerCase();
      return !QUALIFIERS.has(before ?? "");
    })
    .map((match) => wording.slice(Math.max(0, match.index - 50), match.index + match[0].length + 30).trim());
}

/** Every text people read, as `id -> text`: locale leaves by language and key, help articles by file, seed items' screen texts by file and field. */
function readTexts() {
  const texts = readSeedTexts();
  for (const language of LANGUAGES) {
    for (const [key, text] of readLocale(language)) texts.set(`${language} ${key}`, text);
    for (const file of fs.readdirSync(path.join(HELP, language)).filter((name) => name.endsWith(".md"))) {
      texts.set(`help/${language}/${file}`, fs.readFileSync(path.join(HELP, language, file), "utf8"));
    }
  }
  return texts;
}

const found = new Map();
const problems = [];
for (const [id, text] of readTexts()) {
  const uses = bareModelUses(text);
  if (uses.length > 0) found.set(id, uses);
  for (const { name, use } of RETIRED) {
    const match = text.match(name);
    if (match !== null) problems.push(`${id}: "${match[0]}" is retired; say "${use}".`);
  }
}
if (process.argv.includes("--list")) {
  for (const [id, uses] of found) console.log([id, ...uses.map((use) => `  … ${use} …`)].join("\n"));
}
const baseline = JSON.parse(fs.readFileSync(BASELINE, "utf8"));
for (const [id, entry] of Object.entries(baseline)) {
  const { count, reason } = entry ?? {};
  if (!Number.isInteger(count) || count < 1 || typeof reason !== "string" || reason.trim() === "") {
    problems.push(`${id}: a baseline entry needs a whole count of at least 1 and a reason.`);
  }
}
for (const [id, uses] of found) {
  const allowed = baseline[id]?.count ?? 0;
  if (uses.length > allowed)
    problems.push(
      `${id}: ${uses.length} bare "model" (baseline ${allowed}). Say which model: LLM, data model or the kind's name.`,
    );
}
for (const [id, entry] of Object.entries(baseline)) {
  const now = found.get(id)?.length ?? 0;
  const count = entry?.count;
  if (Number.isInteger(count) && now < count)
    problems.push(`${id}: ${now} bare "model" now, baseline ${count}. Lower or remove its entry.`);
}
if (problems.length > 0) {
  console.error(problems.join("\n"));
  process.exit(1);
}
const total = [...found.values()].reduce((sum, uses) => sum + uses.length, 0);
console.log(`Model wording: ${total} bare "model" in ${found.size} texts, all in the baseline.`);

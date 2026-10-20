#!/usr/bin/env node
// Which German texts no longer match their English source (Johannes, 2026-10-20: English
// first, German in one pass). `src/i18n/translation-sources.de.json` records, per key, a
// hash of the English text the German was translated from. A German text is stale when
// the English has changed since, and untranslated when no source is recorded.
//
//   npm run i18n:stale              list stale and untranslated keys
//   npm run i18n:stale -- --summary print the counts only (part of `npm run check`)
//   npm run i18n:stale -- --accept  record the current English as the source of every
//                                   German text, after a translation pass
//   npm run i18n:stale -- --accept <key> …  the same for single keys
import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const LOCALES = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..", "src", "i18n", "locales");
const SOURCES = path.resolve(LOCALES, "..", "translation-sources.de.json");

/** Every leaf as `area.dotted.key -> text`, with the area taken from the file name. */
function readLocale(language) {
  const texts = new Map();
  const walk = (value, prefix) => {
    if (typeof value === "string") texts.set(prefix, value);
    else if (value !== null && typeof value === "object") {
      for (const [key, child] of Object.entries(value)) walk(child, `${prefix}.${key}`);
    }
  };
  for (const file of fs.readdirSync(path.join(LOCALES, language)).filter((name) => name.endsWith(".json"))) {
    walk(JSON.parse(fs.readFileSync(path.join(LOCALES, language, file), "utf8")), file.slice(0, -".json".length));
  }
  return texts;
}

export const hashText = (text) => createHash("sha256").update(text, "utf8").digest("hex").slice(0, 16);

function writeSources(sources) {
  const sorted = Object.fromEntries([...sources].sort(([left], [right]) => (left < right ? -1 : 1)));
  fs.writeFileSync(SOURCES, `${JSON.stringify(sorted, null, 2)}\n`);
}

const english = readLocale("en");
const german = readLocale("de");
const sources = new Map(Object.entries(fs.existsSync(SOURCES) ? JSON.parse(fs.readFileSync(SOURCES, "utf8")) : {}));
const args = process.argv.slice(2);

if (args[0] === "--accept") {
  const keys = args.length > 1 ? args.slice(1) : [...german.keys()];
  for (const key of keys) {
    if (!english.has(key)) throw new Error(`No English text for ${key}`);
    sources.set(key, hashText(english.get(key)));
  }
  for (const key of [...sources.keys()]) if (!german.has(key)) sources.delete(key);
  writeSources(sources);
  console.log(`Recorded the English source of ${keys.length} German text(s).`);
} else {
  const stale = [...german.keys()].filter((key) => sources.has(key) && sources.get(key) !== hashText(english.get(key) ?? ""));
  const untranslated = [...german.keys()].filter((key) => !sources.has(key));
  const summaryOnly = args[0] === "--summary";
  if (!summaryOnly) {
    for (const key of stale) console.log(`stale         ${key}\n  en: ${english.get(key)}\n  de: ${german.get(key)}`);
    for (const key of untranslated) console.log(`untranslated  ${key}\n  en: ${english.get(key)}\n  de: ${german.get(key)}`);
  }
  const counts = `${stale.length} stale, ${untranslated.length} untranslated of ${german.size} German texts`;
  console.log(summaryOnly ? `Translations: ${counts} (list them: npm run i18n:stale).` : `\n${counts}.`);
}

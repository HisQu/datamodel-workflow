#!/usr/bin/env node
// Which German texts no longer match their English source (Johannes, 2026-10-20: English
// first, German in one pass). `src/i18n/translation-sources.de.json` records, per key, a
// hash of the English text the German was translated from. A German text is stale when
// the English has changed since, and untranslated when no source is recorded. A recorded
// source whose German text is gone is listed too; `--accept` drops it.
//
//   npm run i18n:stale              list stale and untranslated keys
//   npm run i18n:stale -- --summary print the counts only (part of `just check-web`)
//   npm run i18n:stale -- --accept  record the current English as the source of every
//                                   German text, after a translation pass
//   npm run i18n:stale -- --accept <key> …  the same for single keys
import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { translationState } from "../src/i18n/translationState.ts";
import { readableJsonText } from "../src/shared/formatting/readableJson.ts";
import { LOCALES, readLocale } from "./localeTexts.mjs";

const SOURCES = path.resolve(LOCALES, "..", "translation-sources.de.json");

export const hashText = (text) => createHash("sha256").update(text, "utf8").digest("hex").slice(0, 16);

function writeSources(sources) {
  fs.writeFileSync(SOURCES, `${readableJsonText(Object.fromEntries(sources))}\n`);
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
  const { stale, untranslated, gone } = translationState(english, german, sources, hashText);
  const summaryOnly = args[0] === "--summary";
  if (!summaryOnly) {
    for (const key of stale) console.log(`stale         ${key}\n  en: ${english.get(key)}\n  de: ${german.get(key)}`);
    for (const key of untranslated)
      console.log(`untranslated  ${key}\n  en: ${english.get(key)}\n  de: ${german.get(key)}`);
    for (const key of gone) console.log(`gone          ${key}`);
  }
  const counts = `${stale.length} stale, ${untranslated.length} untranslated of ${german.size} German texts, ${gone.length} recorded without a text`;
  console.log(summaryOnly ? `Translations: ${counts} (list them: npm run i18n:stale).` : `\n${counts}.`);
}

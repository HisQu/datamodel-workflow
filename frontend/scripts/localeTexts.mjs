// The UI texts as the frontend's checks read them: one map per language from the locale files.
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

export const LOCALES = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..", "src", "i18n", "locales");

/** Every leaf as `area.dotted.key -> text`, with the area taken from the file name. */
export function readLocale(language) {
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

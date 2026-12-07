// The UI texts as the frontend's checks read them: one map per language from the locale files,
// and the screen texts the seed items bring with them.
import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const FRONTEND = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const REPOSITORY = path.dirname(FRONTEND);
export const LOCALES = path.join(FRONTEND, "src", "i18n", "locales");
export const SEED = path.join(REPOSITORY, "server", "seed");

/** How `translation-sources.de.json` records the English text a German one was translated from. */
export const hashText = (text) => createHash("sha256").update(text, "utf8").digest("hex").slice(0, 16);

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

const CONNECTOR_LOCALES = path.join(REPOSITORY, "connector", "src", "locales");

/**
 * Every English and German catalogue people read: the web app's (i18next, `{{name}}` placeholders) and the
 * connector's tray and PC page (`{name}`), each as `{ name, en, de, placeholder }` with `key -> text` maps.
 */
export function readCatalogues() {
  const connector = (file) => {
    const texts = JSON.parse(fs.readFileSync(path.join(CONNECTOR_LOCALES, file), "utf8"));
    const map = (language) => new Map(Object.entries(texts[language]));
    return { name: `connector/${file}`, en: map("en"), de: map("de"), placeholder: /\{(\w+)\}/g };
  };
  return [
    { name: "web", en: readLocale("en"), de: readLocale("de"), placeholder: /\{\{\s*([\w.]+)[^}]*\}\}/g },
    connector("page.json"),
    connector("tray.json"),
  ];
}

/** The fields of a seed item a screen shows: what it is called, what it does, what a person is asked. */
const SHOWN_FIELDS = ["name", "description", "instructions"];
/** A Markdown or Turtle item's header line, as the server reads it (artifacts.py, rdf_item_files.py). */
const HEADER_LINE = {
  ".md": /^<!-- (?:(?<key>[a-z_]+): (?<value>.*)|dmw-[a-z-]+\/\d+) -->$/,
  ".ttl": /^# (?:(?<key>[a-z_]+): (?<value>.*)|dmw-[a-z-]+\/\d+)$/,
};

/**
 * The screen texts of every seed item (`server/seed/<seed>/…/items/…`) as `path field -> text`,
 * the path from the repository's root: a JSON item's name, description, instructions and input
 * labels, its translations' too; a Markdown or Turtle item's header name and description. Prompts,
 * bodies and code are for the agent or the machine, not the screen, and are not read.
 */
export function readSeedTexts() {
  const texts = new Map();
  for (const file of seedItemFiles(SEED, false)) {
    const id = path.relative(REPOSITORY, file).split(path.sep).join("/");
    for (const [field, text] of itemScreenTexts(file)) texts.set(`${id} ${field}`, text);
  }
  return texts;
}

/** The files under an `items` folder below `folder`; a missing seed folder throws, so the check fails closed. */
function* seedItemFiles(folder, inItems) {
  for (const entry of fs.readdirSync(folder, { withFileTypes: true })) {
    const full = path.join(folder, entry.name);
    if (entry.isDirectory() && entry.name !== "__pycache__") yield* seedItemFiles(full, inItems || entry.name === "items");
    else if (entry.isFile() && inItems) yield full;
  }
}

/** One item's screen texts as `[field, text]`; a file that is not an item gives none. */
function itemScreenTexts(file) {
  const extension = path.extname(file);
  if (extension === ".json") return jsonItemTexts(JSON.parse(fs.readFileSync(file, "utf8")));
  const headerLine = HEADER_LINE[extension];
  if (headerLine === undefined) return [];
  const texts = [];
  for (const line of fs.readFileSync(file, "utf8").split(/\r?\n/)) {
    const match = line.match(headerLine);
    if (match === null) break;
    const { key, value } = match.groups ?? {};
    if (key !== undefined && SHOWN_FIELDS.includes(key)) texts.push([key, value]);
  }
  return texts;
}

/** A seed item's own and translated screen texts; JSON that is no DMW item (no `dmw-…` format) gives none. */
function jsonItemTexts(item) {
  if (item === null || typeof item !== "object" || typeof item.format !== "string" || !item.format.startsWith("dmw-")) return [];
  const texts = shownFields(item, "");
  for (const input of Array.isArray(item.declared_inputs) ? item.declared_inputs : []) {
    if (typeof input?.label === "string") texts.push([`declared_inputs.${input.name}.label`, input.label]);
  }
  for (const [language, translation] of Object.entries(item.translations ?? {})) {
    const prefix = `translations.${language}.`;
    texts.push(...shownFields(translation, prefix));
    for (const [slot, label] of Object.entries(translation?.input_labels ?? {})) {
      if (typeof label === "string") texts.push([`${prefix}input_labels.${slot}`, label]);
    }
  }
  return texts;
}

function shownFields(source, prefix) {
  return SHOWN_FIELDS.filter((field) => typeof source?.[field] === "string").map((field) => [`${prefix}${field}`, source[field]]);
}

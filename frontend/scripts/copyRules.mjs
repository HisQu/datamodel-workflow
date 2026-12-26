// DMW's copy rules for every text people read, checked once here for the web app's and the connector's English and
// German catalogues (the copy-rules package, 7 Dec: the orchestrator's proposal "One locale-level check could own
// those rules and replace many component cases without losing a signal", to which Johannes said "Yes", 10:37).
// `check-screen-wording.mjs` runs them; its baseline holds today's allowed findings, each with a reason.
//
//   C-keys, C-placeholders  English and German have the same area files, keys and placeholders, so German never falls
//                           back to English or shows a raw `{{name}}` (structure, not wording). No baseline.
//   C-german                German shows German: a German text that is its English text word for word is an English
//                           copy, unless each of its words is German too (SAME_IN_GERMAN) or the baseline names that
//                           exact text. Not decidable here: English built only of such words ("Start Adapter" for
//                           "Adapter starten"); a reviewer who reads German catches it.
//   C-jsx-words             German shows German in the code too: no words stand in the web app's JSX, or in a title,
//                           label, placeholder or alt, outside a translation.
//   C-entry-number          No bare "#n" (4 Nov list, item 1): a number sign before a number names an entry only right
//                           after "entry" or "Eintrag", in a catalogue or help (no baseline), or before a value
//                           JSX fills in (baselined with what the # marks).
//   C-every-run             No PC on a Run without one (Johannes, 16 Nov, package run-needs-honest): the texts every
//                           Run shows, also one whose steps need no connector, say nothing of a PC, an agent or a
//                           subscription. No baseline.
//   C-id-placeholder        No ID for a name (P-F): a placeholder whose name says it holds an ID, IRI, key, hash,
//                           commit or ref puts that on screen; each one is baselined with why it is shown.
//
// Not decidable from a catalogue, so owned elsewhere: which name a screen picks and its fallback while the name is
// read (each kind's name formatter and its test), which texts a Run of each kind picks (the formatter that picks
// them, such as `hostRoleText`), and the pages as rendered (`just check-visible-ids`, P-I).
import fs from "node:fs";
import { createRequire } from "node:module";
import path from "node:path";
import { LOCALES, readCatalogues } from "./localeTexts.mjs";

const SOURCE = path.resolve(LOCALES, "..", "..");

/** The web app's texts every Run shows, whatever it needs (the inbox entry, the refusals, the log's lines). */
const ON_EVERY_RUN = [
  "threads.inbox.hostOffer",
  "threads.inbox.hostRequest",
  "threads.inbox.badge_one",
  "threads.inbox.badge_other",
  "refusals.not_host",
  "refusals.already_host",
  "refusals.host_lacks_permission",
  "threads.waits.hostLacks",
  "threads.events.hostChanged",
  "threads.events.hostChanged_fromYou",
  "threads.events.hostChanged_toYou",
  "threads.events.hostingReasons.reopened_by_host",
  "threads.fork.explanation",
  "threads.handOff.kinds.fork.description",
];
const RUN_NEEDS_CLAIM = /\bPCs?\b|agent|subscription|Abonnement/i;
const ID_PLACEHOLDER = /^(?:id|iri|urn|hash|commit|key|ref)$|(?:Id|Iri|Urn|Hash|Commit|Key|Ref)$/;
const WORDS = /\p{L}{2,}/u;
/**
 * Words German uses as English writes them: loan words, product and format names, and the standards' own terms
 * (IM-RULES). A German text equal to its English one passes only when every word of it is here; a new word needs a
 * reviewer who reads German.
 */
const SAME_IN_GERMAN = new Set([
  "ACP",
  "Adapter",
  "Administration",
  "Agent",
  "Anthropic",
  "Branch",
  "Cloud",
  "Code",
  "Connector",
  "DE",
  "DMW",
  "Definition",
  "Details",
  "EN",
  "Editor",
  "Fork",
  "Gemini",
  "Graph",
  "Hooks",
  "ID",
  "Import",
  "In",
  "Info",
  "Installation",
  "Issues",
  "LLM",
  "LLMs",
  "Label",
  "Labels",
  "MB",
  "N-Quads",
  "Name",
  "Neon",
  "OpenAI",
  "Optional",
  "PC",
  "Person",
  "Plugins",
  "Problem",
  "Prompt",
  "Prompts",
  "Python",
  "Repository",
  "ResearchSpace",
  "Retro",
  "Review",
  "SPARQL",
  "Schema",
  "Shapes",
  "Skills",
  "Standard",
  "Start",
  "Status",
  "System",
  "Text",
  "Tokens",
  "TriG",
  "Variable",
  "Version",
  "Zoom",
  "comment",
  "definition",
  "in",
  "offline",
  "online",
  "optional",
  "v",
]);
const SHOWN_ATTRIBUTES = new Set(["title", "aria-label", "placeholder", "alt", "label"]);

/** What each rule's finding asks of the author. */
export const COPY_REMEDIES = {
  "C-german": "translate it; a word German uses as it is goes into SAME_IN_GERMAN in copyRules.mjs",
  "C-jsx-words": "put the words in the locale files and show them through t()",
  "C-id-placeholder": "show the thing's name, or say in the baseline why its ID is shown",
  "C-entry-number": "name the entry in words (threads.log.entry), or say in the baseline what the # marks",
};

/** Findings as `{ problems, found }`: problems fail at once; found are `id -> { count, text }` held by the baseline. */
export function copyRuleFindings({ helpTexts }) {
  const problems = [];
  const found = new Map();
  const add = (id, text) => found.set(id, { count: (found.get(id)?.count ?? 0) + 1, text });
  const areas = (language) => new Set(fs.readdirSync(path.join(LOCALES, language)));
  for (const [language, other] of [
    ["en", "de"],
    ["de", "en"],
  ]) {
    for (const area of areas(language))
      if (!areas(other).has(area)) problems.push(`web ${language}/${area} C-keys: no ${other}/${area}; give it both.`);
  }
  for (const { name, en, de, placeholder } of readCatalogues()) {
    const placeholders = (text) =>
      [...text.matchAll(placeholder)]
        .map((match) => match[1])
        .sort()
        .join();
    for (const key of new Set([...en.keys(), ...de.keys()])) {
      const english = en.get(key);
      const german = de.get(key);
      if (english === undefined || german === undefined) {
        problems.push(`${name} ${key} C-keys: only in ${english === undefined ? "German" : "English"}; give it both.`);
        continue;
      }
      if (placeholders(english) !== placeholders(german)) {
        problems.push(
          `${name} ${key} C-placeholders: English has {${placeholders(english)}}, German {${placeholders(german)}}.`,
        );
      }
      const words =
        english
          .replace(placeholder, " ")
          .replace(/<[^>]*>|\$t\([^)]*\)|https?:\/\/\S+/g, " ")
          .match(/\p{L}[\p{L}\p{N}-]*/gu) ?? [];
      if (german === english && !words.every((word) => SAME_IN_GERMAN.has(word)))
        add(`${name} ${key} "${german}" C-german`, german);
      for (const [, held] of english.matchAll(placeholder)) {
        if (ID_PLACEHOLDER.test(held)) add(`${name} ${key} C-id-placeholder`, english);
      }
      for (const [language, text] of [
        ["en", english],
        ["de", german],
      ])
        bareNumbers(`${name} ${language} ${key}`, text, problems);
    }
    if (name === "web") {
      for (const key of ON_EVERY_RUN) {
        for (const [language, texts] of [
          ["en", en],
          ["de", de],
        ]) {
          const text = texts.get(key);
          if (text === undefined)
            problems.push(`web ${language} ${key} C-every-run: no such text; keep the list current.`);
          else if (RUN_NEEDS_CLAIM.test(text))
            problems.push(
              `web ${language} ${key} C-every-run: every Run shows it, so it names no PC, agent or subscription.`,
            );
        }
      }
    }
  }
  for (const [id, text] of helpTexts) bareNumbers(id, text, problems);
  for (const { file, text, bareNumber } of jsxWords()) {
    if (!bareNumber) add(`${file} "${text}" C-jsx-words`, text);
    else if (bareNumberMarks(text).length > 0) add(`${file} "${text}" C-entry-number`, text);
  }
  return { problems, found };
}

/** Each "#7" or "#{{entry}}" in `text` that does not stand right after "entry" or "Eintrag", with the word before it. */
function bareNumberMarks(text) {
  return [...text.matchAll(/(\S*)\s*#(?=\{|\d)/gu)]
    .filter((match) => !/(?:entry|eintrag)$/iu.test(match[1] ?? ""))
    .map((match) => match[0]);
}

function bareNumbers(id, text, problems) {
  for (const mark of bareNumberMarks(text))
    problems.push(`${id} C-entry-number: "${mark}…" names a bare #n; say what it points to.`);
}

/** Words written into the web app's JSX, or into a shown attribute, rather than taken from a translation. */
function jsxWords() {
  const files = [...sourceFiles(SOURCE)];
  if (files.length === 0) return [];
  const ts = createRequire(import.meta.url)("typescript");
  const words = [];
  /** The templates an element's `{…}` shows as text: the value itself, or a branch of `?:`, `&&`, `||` or `??`. */
  const shownTemplates = (expression) => {
    if (ts.isParenthesizedExpression(expression)) return shownTemplates(expression.expression);
    if (ts.isConditionalExpression(expression))
      return [...shownTemplates(expression.whenTrue), ...shownTemplates(expression.whenFalse)];
    if (
      ts.isBinaryExpression(expression) &&
      [ts.SyntaxKind.AmpersandAmpersandToken, ts.SyntaxKind.BarBarToken, ts.SyntaxKind.QuestionQuestionToken].includes(
        expression.operatorToken.kind,
      )
    ) {
      return [...shownTemplates(expression.left), ...shownTemplates(expression.right)];
    }
    return ts.isTemplateExpression(expression) ? [expression] : [];
  };
  const visit = (file, source, node) => {
    const literal = ts.isJsxText(node)
      ? node.text
      : ts.isJsxAttribute(node) &&
          SHOWN_ATTRIBUTES.has(node.name.getText(source)) &&
          node.initializer !== undefined &&
          ts.isStringLiteral(node.initializer)
        ? node.initializer.text
        : null;
    const text = literal?.replace(/&\w+;/g, " ").replace(/\s+/g, " ").trim();
    if (text !== undefined && WORDS.test(text)) words.push({ file, text, bareNumber: false });
    if (ts.isJsxElement(node) || ts.isJsxFragment(node)) {
      // An element's content as it reads, each `{…}` a value: `#{entry}` or `{` (#${n})`}` shows a bare number.
      const content = node.children
        .map((child) => {
          if (ts.isJsxText(child)) return child.text;
          if (!ts.isJsxExpression(child) || child.expression === undefined) return " ";
          const templates = shownTemplates(child.expression);
          return templates.length === 0
            ? "{value}"
            : templates
                .map((template) =>
                  [template.head.text, ...template.templateSpans.map((span) => span.literal.text)].join("{value}"),
                )
                .join(" ");
        })
        .join("");
      words.push({ file, text: content.replace(/\s+/g, " ").trim(), bareNumber: true });
    }
    ts.forEachChild(node, (child) => visit(file, source, child));
  };
  for (const file of files) {
    const source = ts.createSourceFile(
      file,
      fs.readFileSync(file, "utf8"),
      ts.ScriptTarget.Latest,
      true,
      ts.ScriptKind.TSX,
    );
    visit(path.relative(path.dirname(SOURCE), file).split(path.sep).join("/"), source, source);
  }
  return words;
}

/** The web app's own components: no tests, and no generated code. */
function* sourceFiles(folder) {
  for (const entry of fs.readdirSync(folder, { withFileTypes: true })) {
    const full = path.join(folder, entry.name);
    if (entry.isDirectory() && entry.name !== "generated") yield* sourceFiles(full);
    else if (entry.isFile() && entry.name.endsWith(".tsx") && !entry.name.includes(".test.")) yield full;
  }
}

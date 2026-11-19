// /// dmw-tool
// format = "dmw-tool/1"
// item_id = "01a15806-d722-75c5-a78e-28c21211b044"
// name = "render_annotation_guideline"
// description = "Create the annotation guideline from the labels and data-model term cards."
// runtime = "node"
// model_use = "none"
//
// [translations."de"]
// name = "render_annotation_guideline"
// description = "Erstellt die Annotationsrichtlinie aus den Labels und den Begriffskarten des Datenmodells."
// input_labels = {"label_list" = "Labelliste", "properties" = "Annotationseigenschaften", "terms" = "Begriffe"}
// input_descriptions = {"label_list" = "Die Labels, die beim Annotieren verwendet werden.", "properties" = "Die Liste, die angibt, welche Eigenschaften eines Begriffs seine Auslöserphrasen, Beispiele und Anmerkungen enthalten.", "terms" = "Die Klassen und Eigenschaften des Datenmodells mit ihren Auslöserphrasen."}
// setting_labels = {"include_term_iris" = "Begriffsadressen zeigen", "language" = "Sprache", "snippet_words" = "Wörter um Beispiele", "title" = "Titel"}
// setting_descriptions = {"include_term_iris" = "Ob die Webadresse jedes Begriffs in der Richtlinie steht.", "language" = "Die Sprache, in der die Richtlinie die Kategorienamen, Definitionen und Anmerkungen des Datenmodells bevorzugt, etwa en für Englisch oder de für Deutsch; die Labels bleiben, wie die Labelliste sie nennt, und die festen Überschriften und allgemeinen Grundsätze bleiben englisch.", "snippet_words" = "Wie viele Wörter um eine Auslöserphrase jedes Beispiel zeigt.", "title" = "Der Titel der Richtlinie."}
// output_labels = {"guideline" = "Richtlinie"}
// output_descriptions = {"guideline" = "Die Annotationsrichtlinie, geschrieben aus den Labels und den Begriffen des Datenmodells."}
//
// [inputs.label_list]
// label = "Label list"
// accepts = ["item"]
// required = true
// description = "The labels annotators use."
//
// [inputs.properties]
// label = "Annotation properties"
// accepts = ["item"]
// required = true
// description = "The list that says which properties of a term hold its trigger phrases, examples and notes."
//
// [inputs.terms]
// label = "Terms"
// accepts = ["term_cards"]
// required = true
// description = "The data model's classes and properties with their trigger phrases."
//
// [parameters.include_term_iris]
// label = "Show term addresses"
// type = "boolean"
// default = true
// description = "Whether each term's web address is printed in the guideline."
//
// [parameters.language]
// label = "Language"
// type = "string"
// pattern = "^[a-z]{2,3}$"
// default = "en"
// description = "The language in which the guideline prefers the data model's category names, definitions and notes, such as en for English or de for German; the labels stay as the label list names them, and the fixed headings and general principles stay in English."
//
// [parameters.snippet_words]
// label = "Words around examples"
// type = "integer"
// minimum = 0
// maximum = 10
// default = 3
// description = "How many words around a trigger phrase each example shows."
//
// [parameters.title]
// label = "Title"
// type = "string"
// pattern = "^[^\\n]{1,120}$"
// default = "Annotation guideline"
// description = "The guideline's title."
//
// [outputs.guideline]
// label = "Guideline"
// kind = "item"
// description = "The annotation guideline, written from the labels and the data model's terms."
//
// [limits]
// timeout_seconds = 60
// memory_megabytes = 256
// output_megabytes = 8
// ///

// Written new from v1's evidence
// (legacy/deps/Ontology-Development-guidelines/src/rg_ontology_processor/generate_annotation_guidelines.py):
// the guideline is made from the TBox and the curated label list, by code, with no
// prompt, so it is redoable and stays in step with the ontology. As in v1:
// - labels are grouped under their nearest superclass that is not itself a label;
// - each label shows its definition, the ontology's editorial note, and standard
//   examples: one per trigger phrase (longest first), cut from the first usage example
//   that contains it, with the trigger in bold and a few words of context;
// - an unknown ontology term fails the run instead of giving a half guideline.
// New in DMW: the label list's own description, guidelines and examples are part of each
// label, and the result is an artifact item whose derived_from names the exact label
// list and ontology module versions it was made from (Q-43).

import { readRequest, writeResult } from "./dmw-tool-sdk.mjs";

const PRINCIPLES = [
  "Annotate only what the text states explicitly. Leave implied things untagged.",
  "Prefer recall with fidelity to the text: tag every span a label fits, including spelling variants, inflections and abbreviations, not only the examples shown.",
  "Spans may overlap, but rarely: only where the words really support two labels, as a span nested in a longer one or a genuinely double reading. Most spans have one label; in doubt, choose the one the text's own words support best.",
  "Abbreviation stops belong to the span.",
  "The examples are illustrations, not a closed list. The text to tag is in **bold**.",
];

/** The guideline item; the pure core of the tool. */
export function renderGuideline(labelListItem, termCards, propertiesItem, parameters) {
  const properties = propertyRoles(propertiesItem, ["trigger"], ["example", "note"]);
  const labelList = labelListItem.content;
  const cards = new Map(termCards.map((card) => [card.iri, card]));
  const missing = labelList.labels
    .flatMap((label) => label.ontology_terms)
    .filter((iri) => !cards.has(iri));
  if (missing.length > 0) {
    throw new Error(`Unknown ontology terms in the label list: ${[...new Set(missing)].join(", ")}`);
  }
  const labelTerms = new Set(labelList.labels.flatMap((label) => label.ontology_terms));
  const categories = new Map();
  for (const label of labelList.labels) {
    const category = categoryOf(label, cards, labelTerms, parameters.language);
    if (!categories.has(category)) {
      categories.set(category, []);
    }
    categories.get(category).push(label);
  }
  const lines = [`# ${parameters.title}: ${labelList.name}`, ""];
  pushParagraph(lines, labelList.description);
  lines.push("## General principles", "");
  for (const principle of PRINCIPLES) {
    lines.push(`* ${principle}`);
  }
  lines.push("");
  for (const [category, labels] of categories) {
    lines.push(`## Category: ${category}`, "");
    for (const label of labels) {
      lines.push(...labelSection(label, cards, properties, parameters), "");
    }
  }
  const text = `${lines.join("\n").trimEnd()}\n`;
  return {
    kind: "artifact",
    content: {
      kind: "artifact",
      name: `${parameters.title}: ${labelList.name}`,
      description: `Annotation guideline from ontology term cards for ${labelList.name}.`.slice(0, 200),
      media_type: "text/markdown",
      schema: "markdown",
      derived_from: [...derivedFrom(labelListItem, labelList, cards), propertiesItem.ref],
      content: text,
    },
  };
}

function labelSection(label, cards, properties, parameters) {
  const terms = label.ontology_terms.map((iri) => cards.get(iri));
  const lines = [`### Label: ${label.name} (\`${label.key}\`)`, ""];
  if (parameters.include_term_iris && terms.length > 0) {
    lines.push(`* **Ontology terms:** ${terms.map((term) => `\`${term.iri}\``).join(", ")}`, "");
  }
  lines.push("#### Description", "");
  pushParagraph(lines, label.description);
  for (const term of terms) {
    const definition = textIn(term.definition, parameters.language);
    if (definition !== null && definition !== label.description) {
      pushParagraph(lines, `Ontology: ${definition}`);
    }
  }
  const notes = terms.flatMap((term) =>
    properties.note.flatMap((property) => annotationTexts(term, property, parameters.language)),
  );
  for (const note of unique(notes)) {
    lines.push(`* **Note:** ${note}`);
  }
  if (notes.length > 0) {
    lines.push("");
  }
  if (label.guidelines.trim() !== "") {
    lines.push("#### When to use it", "");
    pushParagraph(lines, label.guidelines);
  }
  const triggers = unique(
    terms.flatMap((term) => properties.trigger.flatMap((property) => annotationTexts(term, property, null))),
  );
  const usage = unique(
    terms.flatMap((term) => properties.example.flatMap((property) => annotationTexts(term, property, null))),
  );
  const examples = standardExamples(triggers, usage, parameters.snippet_words);
  const shown = new Set(examples.map((example) => example.value.toLowerCase()));
  const listed = label.examples.filter((example) => !shown.has(example.toLowerCase()));
  if (examples.length > 0 || listed.length > 0) {
    lines.push("#### Standard examples", "");
    for (const example of examples) {
      lines.push(`* Text: ${example.snippet}  `);
      lines.push(`  Annotation: \`[Type: ${label.key}, Value: "${example.value}"]\``);
    }
    for (const example of listed) {
      lines.push(`* From the label list: ${example}`);
    }
    lines.push("");
  }
  return trimTrailingBlank(lines);
}

/** Per trigger, longest first: a snippet of the first usage example containing it. */
function standardExamples(triggers, usage, window) {
  const examples = [];
  const seen = new Set();
  const longestFirst = [...triggers].sort((left, right) => right.length - left.length);
  for (const trigger of longestFirst) {
    const found = snippetFor(trigger, usage, window);
    const example = found ?? { snippet: `**${trigger}**`, value: trigger };
    const signature = `${example.snippet}\u0000${example.value.toLowerCase()}`;
    if (!seen.has(signature)) {
      seen.add(signature);
      examples.push(example);
    }
  }
  return examples;
}

function snippetFor(trigger, usage, window) {
  const pattern = new RegExp(escapeRegExp(trigger), "iu");
  for (const text of usage) {
    const match = pattern.exec(text);
    if (match !== null) {
      return { snippet: snippet(text, match.index, match[0], window), value: match[0] };
    }
  }
  return null;
}

/** Up to `window` words before and after the match, the match in bold. */
function snippet(text, start, matched, window) {
  const end = start + matched.length;
  const before = text.slice(0, start).split(/\s+/u).filter(Boolean);
  const after = text.slice(end).split(/\s+/u).filter(Boolean);
  const kept = before.slice(Math.max(0, before.length - window));
  const parts = [];
  if (kept.length < before.length) {
    parts.push("…");
  }
  parts.push(...kept, `**${matched}**`, ...after.slice(0, window));
  if (after.length > window) {
    parts.push("…");
  }
  return parts.join(" ");
}

/** The nearest superclass that is not a label's own term, by breadth-first search. */
function categoryOf(label, cards, labelTerms, language) {
  const start = label.ontology_terms[0];
  if (start === undefined) {
    return "Other";
  }
  const queue = [...(cards.get(start).parents ?? [])];
  const visited = new Set([start]);
  let root = start;
  while (queue.length > 0) {
    const iri = queue.shift();
    if (visited.has(iri) || !cards.has(iri)) {
      continue;
    }
    visited.add(iri);
    if (!labelTerms.has(iri)) {
      return displayLabel(cards.get(iri), language);
    }
    root = iri;
    queue.push(...(cards.get(iri).parents ?? []));
  }
  // No superclass outside the label list: the label's own top class names the group.
  return displayLabel(cards.get(root), language);
}

function derivedFrom(labelListItem, labelList, cards) {
  const modules = new Set();
  for (const iri of labelList.labels.flatMap((label) => label.ontology_terms)) {
    if (typeof cards.get(iri).module === "string") {
      modules.add(cards.get(iri).module);
    }
  }
  return [labelListItem.ref, ...[...modules].sort()];
}

function displayLabel(card, language) {
  const labels = card.labels ?? [];
  const preferred =
    labels.find((label) => languageOf(label) === language) ??
    labels.find((label) => languageOf(label) === null) ??
    labels[0];
  if (preferred !== undefined) {
    return textOf(preferred);
  }
  return card.iri.split(/[#/]/u).pop();
}

/** Literal values of one annotation property on a card, preferred language first. */
function annotationTexts(card, property, language) {
  const values = card.annotations?.[property] ?? [];
  const ordered =
    language === null
      ? values
      : [...values].sort((left, right) => rank(left, language) - rank(right, language));
  return ordered.map(textOf).filter((text) => text.trim() !== "");
}

function rank(value, language) {
  const valueLanguage = languageOf(value);
  if (valueLanguage === language) {
    return 0;
  }
  return valueLanguage === null ? 1 : 2;
}

function textIn(value, language) {
  if (value === null || value === undefined) {
    return null;
  }
  if (Array.isArray(value)) {
    const sorted = [...value].sort((left, right) => rank(left, language) - rank(right, language));
    return sorted.length > 0 ? textOf(sorted[0]) : null;
  }
  return textOf(value);
}

function textOf(value) {
  return typeof value === "string" ? value : value.text;
}

function languageOf(value) {
  return typeof value === "string" ? null : (value.language ?? null);
}

function pushParagraph(lines, text) {
  const trimmed = text.trim();
  if (trimmed !== "") {
    lines.push(...trimmed.split("\n").map((line) => line.trimEnd()), "");
  }
}

function trimTrailingBlank(lines) {
  while (lines.length > 0 && lines[lines.length - 1] === "") {
    lines.pop();
  }
  return lines;
}

function unique(values) {
  return [...new Set(values)];
}

function escapeRegExp(text) {
  return text.replace(/[.*+?^${}()|[\]\\]/gu, "\\$&");
}


function propertyRoles(item, requiredRoles, optionalRoles = []) {
  const content = typeof item.content.content === "string" ? JSON.parse(item.content.content) : item.content.content;
  const roles = { ...content?.roles };
  for (const role of optionalRoles) {
    if (roles[role] === undefined) {
      roles[role] = [];
    }
  }
  for (const role of [...requiredRoles, ...optionalRoles]) {
    if (!Array.isArray(roles?.[role]) || !roles[role].every((iri) => typeof iri === "string")) {
      throw new Error(`Term properties must supply a list of IRIs for role "${role}".`);
    }
  }
  return roles;
}

const request = await readRequest();
await writeResult({
  guideline: renderGuideline(
    request.inputs.label_list,
    request.inputs.terms,
    request.inputs.properties,
    request.parameters,
  ),
});

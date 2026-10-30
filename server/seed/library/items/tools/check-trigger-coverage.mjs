// /// dmw-tool
// format = "dmw-tool/1"
// item_id = "01a15806-d722-75c5-a78e-28c0aa64b7bf"
// name = "check_trigger_coverage"
// description = "Find the data model’s trigger phrases that never occur in the corpus."
// runtime = "node"
// model_use = "none"
//
// [translations."de"]
// name = "check_trigger_coverage"
// description = "Findet Auslöserphrasen des Datenmodells, die im Korpus nicht vorkommen."
//
// [inputs.corpus]
// accepts = ["text_units"]
// required = true
//
// [inputs.expanded]
// accepts = ["text_units"]
// required = false
//
// [inputs.properties]
// accepts = ["item"]
// required = true
// description = "Artifact containing annotation-property roles."
//
// [inputs.terms]
// accepts = ["term_cards"]
// required = true
//
// [parameters.maximum_examples]
// type = "integer"
// minimum = 1
// maximum = 20
// default = 3
//
// [outputs.misses]
// kind = "item_refs"
// description = "Missed triggers linked to their terms."
//
// [outputs.report]
// kind = "check_report"
//
// [limits]
// timeout_seconds = 600
// memory_megabytes = 512
// output_megabytes = 16
// ///

// Written new from v1's evidence
// (legacy/deps/Ontology-Development-guidelines/src/rg_ontology_processor/check_rg_local.py):
// every trigger phrase the guideline is built from should occur in the corpus, or
// annotators are taught a word they will never see. As in v1:
// - a trigger that ends in a full stop must match exactly, between word boundaries;
// - any other trigger matches as the start of a word, so "presb" finds "presbiter";
// - matching ignores case and looks at the original text and, if given, the text with
//   its abbreviations expanded;
// - a trigger is found as soon as it occurs once; a few units are kept as examples.
// The report is a value in the Thread: a person reads the misses and decides whether to
// fix the trigger, the abbreviation table or nothing.

import { readRequest, writeResult, scopeDigest } from "./dmw-tool-sdk.mjs";

/** The coverage report; the pure core of the tool. */
export function triggerCoverage(terms, corpus, expanded, propertiesItem, parameters, corpusDigest = null) {
  const properties = propertyRoles(propertiesItem, ["trigger"]);
  const pending = [];
  for (const term of terms) {
    for (const trigger of triggersOf(term, properties.trigger)) {
      pending.push({ term: term.iri, trigger, pattern: triggerPattern(trigger), examples: [] });
    }
  }
  let unitsRead = 0;
  let remaining = pending.length;
  function scan(source) {
    if (remaining === 0) return;
    for (const unit of source) {
      unitsRead += 1;
      for (const entry of pending) {
        if (entry.examples.length >= parameters.maximum_examples) continue;
        if (entry.pattern.test(unit.text) && !entry.examples.includes(unit.unit)) {
          entry.examples.push(unit.unit);
          if (entry.examples.length === parameters.maximum_examples) remaining -= 1;
        }
      }
      if (remaining === 0) break;
    }
  }
  scan(corpus);
  if (expanded != null) scan(expanded);
  const checked = pending.map(({ term, trigger, examples }) => ({
    term, trigger, found: examples.length > 0, examples,
  }));
  const misses = checked.filter((entry) => !entry.found);
  return {
    status: misses.length === 0 ? "passed" : "failed",
    summary:
      `${checked.length - misses.length} of ${checked.length} trigger phrases occur ` +
      `in ${unitsRead} text units read; corpus scope digest: ${corpusDigest}.`,
    misses: misses.map(({ term, trigger }) => ({ term, trigger })),
    found: checked.filter((entry) => entry.found),
  };
}

function triggersOf(term, properties) {
  const values = properties.flatMap((property) => term.annotations?.[property] ?? []);
  const texts = values.map((value) => (typeof value === "string" ? value : value.text).trim());
  return [...new Set(texts.filter((text) => text !== ""))];
}

function triggerPattern(trigger) {
  const escaped = trigger.replace(/[.*+?^${}()|[\]\\]/gu, "\\$&");
  if (trigger.endsWith(".")) {
    return new RegExp(`(?:^|\\s|\\()${escaped}(?=\\s|$|[.,;:)])`, "iu");
  }
  return new RegExp(`(?<![\\p{L}\\p{N}])${escaped}\\p{L}*(?![\\p{L}\\p{N}])`, "iu");
}


function propertyRoles(item, requiredRoles) {
  const content = typeof item.content.content === "string" ? JSON.parse(item.content.content) : item.content.content;
  const roles = content?.roles;
  for (const role of requiredRoles) {
    if (!Array.isArray(roles?.[role]) || !roles[role].every((iri) => typeof iri === "string")) {
      throw new Error(`Term properties must supply a list of IRIs for role "${role}".`);
    }
  }
  return roles;
}

const request = await readRequest();
const report = triggerCoverage(
  request.inputs.terms,
  request.inputs.corpus,
  request.inputs.expanded ?? null,
  request.inputs.properties,
  request.parameters,
  scopeDigest("corpus"),
);
const compare = (a, b) => a < b ? -1 : a > b ? 1 : 0;
const misses = report.misses
  .slice()
  .sort((a, b) => compare(a.term, b.term) || compare(a.trigger, b.trigger))
  .map(({ term, trigger }) => ({ ref: term, refers_to: "term", label: trigger, score: 0 }));
await writeResult({ report, misses });

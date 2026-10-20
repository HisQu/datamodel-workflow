// /// dmw-tool
// format = "dmw-tool/1"
// item_id = "01a15806-d722-75c5-a78e-28c0aa64b7bf"
// name = "check_trigger_coverage"
// description = "Search the corpus for every trigger phrase of the ontology's terms and report the ones it never finds."
// runtime = "node"
// model_use = "none"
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

import { readRequest, writeResult } from "./dmw-tool-sdk.mjs";

/** The coverage report; the pure core of the tool. */
export function triggerCoverage(terms, corpus, expanded, propertiesItem, parameters) {
  const properties = propertyRoles(propertiesItem, ["trigger"]);
  const texts = [...corpus, ...(expanded ?? [])];
  const checked = [];
  for (const term of terms) {
    for (const trigger of triggersOf(term, properties.trigger)) {
      const pattern = triggerPattern(trigger);
      const units = [];
      for (const unit of texts) {
        if (units.length >= parameters.maximum_examples) {
          break;
        }
        if (pattern.test(unit.text) && !units.includes(unit.unit)) {
          units.push(unit.unit);
        }
      }
      checked.push({ term: term.iri, trigger, found: units.length > 0, examples: units });
    }
  }
  const misses = checked.filter((entry) => !entry.found);
  return {
    status: misses.length === 0 ? "passed" : "failed",
    summary:
      `${checked.length - misses.length} of ${checked.length} trigger phrases occur ` +
      `in ${corpus.length} text units.`,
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
await writeResult({
  report: triggerCoverage(
    request.inputs.terms,
    request.inputs.corpus,
    request.inputs.expanded ?? null,
    request.inputs.properties,
    request.parameters,
  ),
});

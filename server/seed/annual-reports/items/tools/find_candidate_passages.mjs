// /// dmw-tool
// format = "dmw-tool/1"
// item_id = "01a15428-d253-7f47-a964-2d8a578402a8"
// name = "find_candidate_passages"
// description = "Keep the passages of a chapter that mention glossary terms, in reading order."
// runtime = "node"
// model_use = "none"
//
// [inputs.glossary]
// accepts = ["item"]
// required = true
// description = "The glossary artifact (dmw-term-glossary/1): terms with German and English wordings."
//
// [inputs.paragraphs]
// accepts = ["text_units"]
// required = true
// description = "The chapter's paragraphs, in reading order."
//
// [inputs.rows]
// accepts = ["text_units"]
// required = false
// description = "The chapter's table rows, in reading order."
//
// [parameters.maximum_units]
// type = "integer"
// minimum = 1
// maximum = 500
// default = 80
// description = "Keep at most this many passages, those with the most distinct terms."
//
// [parameters.minimum_hits]
// type = "integer"
// minimum = 1
// maximum = 10
// default = 1
// description = "A passage is kept if it mentions at least this many distinct glossary terms."
//
// [outputs.candidates]
// kind = "text_units"
// description = "The kept passages, unchanged, with their segment references."
//
// [limits]
// timeout_seconds = 60
// memory_megabytes = 256
// output_megabytes = 16
// ///

// Cuts a long chapter down to the passages worth an agent's attention, with no model and
// no cost. A passage counts the distinct glossary terms it mentions: a term is mentioned
// when any of its German or English wordings occurs in the text, ignoring case. Substring
// matching is deliberate, so German compounds match ("Entwicklungskosten" inside
// "Entwicklungskostenquote"). The passages come back unchanged, so every later quote
// still points at the corpus.
//
// The glossary is an artifact with schema dmw-term-glossary/1:
//   {terms: [{key, label, de: [wording], en: [wording], note}]}
// Paragraphs come first, then table rows, each list in its own reading order: a text
// unit carries its segment reference but no offset, so the two lists cannot be
// interleaved exactly. When more passages qualify than `maximum_units`, the ones with the
// most distinct terms are kept, earlier ones first among equals.

import { readRequest, writeResult } from "./dmw-tool-sdk.mjs";

const GLOSSARY_SCHEMA = "dmw-term-glossary/1";

/** The candidate passages of a chapter; the pure core of the tool. */
export function findCandidatePassages(paragraphs, rows, glossaryItem, parameters) {
  const terms = glossaryTerms(glossaryItem);
  const scored = [...paragraphs, ...(rows ?? [])]
    .map((unit, position) => ({ unit, position, hits: distinctHits(unit.text, terms) }))
    .filter((candidate) => candidate.hits >= parameters.minimum_hits);
  const kept = scored
    .toSorted((first, second) => second.hits - first.hits || first.position - second.position)
    .slice(0, parameters.maximum_units);
  return kept
    .toSorted((first, second) => first.position - second.position)
    .map((candidate) => candidate.unit);
}

function glossaryTerms(glossaryItem) {
  const artifact = glossaryItem.content;
  if (artifact.schema !== GLOSSARY_SCHEMA) {
    throw new Error(`The glossary must be an artifact with schema ${GLOSSARY_SCHEMA}.`);
  }
  const terms = artifact.content.terms.map((term) => ({
    key: term.key,
    wordings: [...term.de, ...term.en]
      .map((wording) => wording.trim().toLowerCase())
      .filter((wording) => wording.length > 0),
  }));
  if (terms.every((term) => term.wordings.length === 0)) {
    throw new Error("The glossary has no wordings to look for.");
  }
  return terms;
}

function distinctHits(text, terms) {
  const folded = text.toLowerCase();
  return terms.filter((term) => term.wordings.some((wording) => folded.includes(wording)))
    .length;
}

const request = await readRequest();
await writeResult({
  candidates: findCandidatePassages(
    request.inputs.paragraphs,
    request.inputs.rows,
    request.inputs.glossary,
    request.parameters,
  ),
});

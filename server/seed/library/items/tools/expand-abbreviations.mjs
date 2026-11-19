// /// dmw-tool
// format = "dmw-tool/1"
// item_id = "01a15806-d722-75c5-a78e-28c1322e487b"
// name = "expand_abbreviations"
// description = "Expand known abbreviations and retain links to the original text passages."
// runtime = "node"
// model_use = "none"
//
// [translations."de"]
// name = "expand_abbreviations"
// description = "Schreibt bekannte Abkürzungen aus und erhält die Zuordnung zu den ursprünglichen Textstellen."
// input_labels = {"table" = "Abkürzungstabelle", "units" = "Texte"}
// input_descriptions = {"table" = "Die Tabelle der Abkürzungen und ihrer Auflösungen.", "units" = "Die Texte, in denen Abkürzungen ausgeschrieben werden, etwa Köpfe und Untereinträge eines Korpus."}
// setting_labels = {"inline" = "Texte zurückgeben"}
// setting_descriptions = {"inline" = "Ob die ausgeschriebenen Texte direkt zurückkommen; sonst gehen sie nur in eine Datei für einen späteren Schritt."}
// output_labels = {"expanded" = "Ausgeschriebene Texte", "expanded_file" = "Ausgeschriebene Datei"}
// output_descriptions = {"expanded" = "Die Texte mit ausgeschriebenen Abkürzungen, jeweils mit ihrer ursprünglichen Textstelle verknüpft; leer, wenn Texte zurückgeben aus ist.", "expanded_file" = "Eine Datei auf diesem PC mit jedem ausgeschriebenen Text und seiner ursprünglichen Länge, für einen späteren Schritt desselben Durchlaufs."}
//
// [inputs.table]
// label = "Abbreviation table"
// accepts = ["item"]
// required = true
// description = "The table of abbreviations and what they stand for."
//
// [inputs.units]
// label = "Texts"
// accepts = ["text_units"]
// required = true
// description = "The texts in which abbreviations are written out, such as a corpus's headers and subentries."
//
// [parameters.inline]
// label = "Return texts"
// type = "boolean"
// default = true
// description = "Whether the expanded texts come back directly; otherwise they only go to a file for a later step."
//
// [outputs.expanded]
// label = "Expanded texts"
// kind = "text_units"
// description = "The texts with abbreviations written out, each linked to its original passage; empty unless Return texts is on."
//
// [outputs.expanded_file]
// label = "Expanded file"
// kind = "derived"
// description = "A file on this PC with each expanded text and its original length, for a later step of the same Run."
//
// [limits]
// timeout_seconds = 3600
// memory_megabytes = 512
// output_megabytes = 64
// ///

// Written new from v1's evidence (legacy/deps/Embedding/src/embedding/resolve_abbreviations.py,
// resolve_text_with_abbreviations): longest abbreviation first, whole words only, the
// table's own case rule. Where v1 removed every full stop, replaced, and put the stops
// back, this tool matches abbreviations with their stops in place, left to right, so
// each expanded span maps back to the exact span it replaced. The corpus never changes:
// the result is derived text with a map to the original code points.
//
// The table is an artifact with schema dmw-abbreviation-table/1:
//   {entries: [{abbreviation, expansion}], case_sensitive, source}
// The map follows the text_units value kind: each output unit's source_map covers its
// whole text in order, one span per unchanged run and one per expansion. Offsets count
// Unicode code points, like DMW's segment offsets. If an input unit was itself derived
// (it has a source_map), the new map points through it to the original text.
//
// The units may be a whole corpus ("Embed the corpus", workflow design 0.4), so the result
// also stays on this PC as derived data, one unit at a time (expanded-units/1, JSON Lines:
// {unit, text, text_sha256, raw_length, source_map}); the Run's next step reads it by the
// digest its `derived` value records. With `inline` unset nothing larger than that manifest
// enters the Thread; with it set (the default, as before) the units come inline as well.

import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { derivedData, derivedWorkFolder, iterTextUnits, readRequest, writeResult } from "./dmw-tool-sdk.mjs";

const TABLE_SCHEMA = "dmw-abbreviation-table/1";
const EXPANDED_FORMAT = "expanded-units/1";
const UNITS_FILE = "units.jsonl";

/** Expand every unit; the pure core of the tool. */
export function expandUnits(units, tableItem) {
  const table = abbreviationTable(tableItem);
  return Array.from(units, (unit) => expandUnit(unit, table));
}

/** The same, one unit at a time, for inputs of any size. */
export function* expandEach(units, tableItem) {
  const table = abbreviationTable(tableItem);
  for (const unit of units) yield { ...expandUnit(unit, table), raw_length: Array.from(unit.text).length };
}

function abbreviationTable(tableItem) {
  const artifact = tableItem.content;
  if (artifact.schema !== TABLE_SCHEMA) {
    throw new Error(`The table must be an artifact with schema ${TABLE_SCHEMA}.`);
  }
  const caseSensitive = artifact.content.case_sensitive === true;
  const fold = (text) => (caseSensitive ? text : text.toLowerCase());
  const entries = artifact.content.entries
    .map((entry) => ({
      abbreviation: Array.from(fold(entry.abbreviation)),
      expansion: Array.from(entry.expansion),
    }))
    .filter((entry) => entry.abbreviation.length > 0)
    // Longest first, so "par. eccl." wins over "eccl.". Ties keep table order.
    .sort((left, right) => right.abbreviation.length - left.abbreviation.length);
  return { entries, fold };
}

function expandUnit(unit, table) {
  const original = Array.from(unit.text);
  const folded = Array.from(table.fold(unit.text));
  // Folding can change the number of code points (rare letters); then match on the
  // original text exactly, never on a misaligned copy.
  const comparable = folded.length === original.length ? folded : original;
  const output = [];
  const spans = [];
  let unchangedStart = 0;
  let position = 0;
  while (position < original.length) {
    const entry = matchAt(comparable, position, table.entries);
    if (entry === null) {
      position += 1;
      continue;
    }
    pushUnchanged(original, unchangedStart, position, output, spans);
    const start = output.length;
    output.push(...entry.expansion);
    spans.push({
      start,
      end: output.length,
      original_start: position,
      original_end: position + entry.abbreviation.length,
    });
    position += entry.abbreviation.length;
    unchangedStart = position;
  }
  pushUnchanged(original, unchangedStart, original.length, output, spans);
  const text = output.join("");
  return {
    unit: unit.unit,
    text,
    text_sha256: `sha256:${createHash("sha256").update(text, "utf8").digest("hex")}`,
    source_map: throughEarlierMap(spans, unit.source_map ?? []),
  };
}

function pushUnchanged(original, from, to, output, spans) {
  if (to <= from) {
    return;
  }
  const start = output.length;
  output.push(...original.slice(from, to));
  spans.push({ start, end: output.length, original_start: from, original_end: to });
}

/** The longest entry that matches at `position` as a whole word, or null. */
function matchAt(text, position, entries) {
  if (position > 0 && isWordCharacter(text[position - 1])) {
    return null;
  }
  for (const entry of entries) {
    const end = position + entry.abbreviation.length;
    if (end > text.length || !sameAt(text, position, entry.abbreviation)) {
      continue;
    }
    // An abbreviation that ends in a letter must not run into the next word;
    // one that ends in a full stop is complete by itself.
    const last = entry.abbreviation[entry.abbreviation.length - 1];
    if (isWordCharacter(last) && end < text.length && isWordCharacter(text[end])) {
      continue;
    }
    return entry;
  }
  return null;
}

function sameAt(text, position, characters) {
  for (let index = 0; index < characters.length; index += 1) {
    if (text[position + index] !== characters[index]) {
      return false;
    }
  }
  return true;
}

function isWordCharacter(character) {
  return /[\p{L}\p{N}]/u.test(character);
}

/**
 * Point each new span at the original text when the input text was already derived.
 * An unchanged span maps position by position; a span that replaced text maps as a whole.
 */
function throughEarlierMap(spans, earlierMap) {
  if (earlierMap.length === 0) {
    return spans;
  }
  return spans.map((span) => ({
    start: span.start,
    end: span.end,
    original_start: originalPosition(span.original_start, earlierMap, "start"),
    original_end: originalPosition(span.original_end, earlierMap, "end"),
  }));
}

function originalPosition(position, earlierMap, side) {
  for (const span of earlierMap) {
    const inside =
      side === "start"
        ? position >= span.start && position < span.end
        : position > span.start && position <= span.end;
    if (!inside) {
      continue;
    }
    const sameLength = span.end - span.start === span.original_end - span.original_start;
    if (sameLength) {
      return span.original_start + (position - span.start);
    }
    return side === "start" ? span.original_start : span.original_end;
  }
  // A position past the last span: the end of the original.
  return earlierMap[earlierMap.length - 1].original_end;
}

/** JSON with sorted keys: the digest of a manifest is the same wherever it is computed. */
function canonical(value) {
  if (Array.isArray(value)) return `[${value.map(canonical).join(",")}]`;
  if (value !== null && typeof value === "object") {
    return `{${Object.keys(value).sort().map((key) => `${JSON.stringify(key)}:${canonical(value[key])}`).join(",")}}`;
  }
  return JSON.stringify(value);
}

function sha256(text) {
  return `sha256:${createHash("sha256").update(text, "utf8").digest("hex")}`;
}

const request = readRequest();
const table = request.inputs.table;
// Written to a scratch file first: its digest names the folder it ends in.
const scratch = path.join(derivedWorkFolder("expanded-units"), `${process.pid}-${Date.now()}.jsonl`);
const hash = createHash("sha256");
const inline = [];
let count = 0;
const output = fs.openSync(scratch, "w");
try {
  for (const unit of expandEach(iterTextUnits("units"), table)) {
    const line = `${canonical(unit)}\n`;
    fs.writeSync(output, line, null, "utf8");
    hash.update(line, "utf8");
    count += 1;
    if (request.parameters.inline === true) {
      const { raw_length: _length, ...shown } = unit;
      inline.push(shown);
    }
  }
} finally {
  fs.closeSync(output);
}
const manifest = {
  format: EXPANDED_FORMAT,
  table: table.ref,
  unit_count: count,
  files: [{ path: UNITS_FILE, sha256: `sha256:${hash.digest("hex")}` }],
};
const digest = sha256(canonical(manifest));
const target = path.join(derivedData(digest), UNITS_FILE);
// The same units expanded the same way are already there from an earlier run: keep those.
if (fs.existsSync(target)) fs.rmSync(scratch, { force: true });
else fs.renameSync(scratch, target);
writeResult({ expanded: inline, expanded_file: { kind: EXPANDED_FORMAT, digest, manifest } });

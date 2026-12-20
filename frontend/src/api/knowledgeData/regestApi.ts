import type { ServedRegestView, ServedStatement, ServedValue } from "../../vendor/regest-view";
import { requestJson, withQuery } from "../http/httpClient";
import {
  readArray,
  readInteger,
  readLiteral,
  readNullableInteger,
  readNullableString,
  readObject,
  readOneOf,
  readString,
  type JsonObject,
} from "../http/jsonDecoding";

type RegestAnchor = ServedStatement["anchors"][number];
type RegestSource = ServedRegestView["parts"][number];

const strings = (value: unknown, context: string) => readArray(value, context, (item) => readString({ item }, "item"));
function readSource(value: unknown): RegestSource {
  const source = readObject(value, "source");
  return {
    key: readString(source, "key"),
    text: readString(source, "text"),
    start: readNullableInteger(source, "start"),
    end: readNullableInteger(source, "end"),
    parents: strings(source["parents"], "parents"),
    kind: readNullableString(source, "kind"),
    ordinal: readNullableInteger(source, "ordinal"),
    segment_path: readNullableString(source, "segment_path"),
  };
}
function readAnchor(value: unknown): RegestAnchor {
  const anchor = readObject(value, "anchor");
  return {
    target: readNullableString(anchor, "target"),
    source: readNullableString(anchor, "source"),
    start: readNullableInteger(anchor, "start"),
    end: readNullableInteger(anchor, "end"),
    quote: readNullableString(anchor, "quote"),
    status: readOneOf(anchor, "status", ["placed", "missing", "invalid", "ambiguous"]),
  };
}
function readValue(row: JsonObject): ServedValue {
  const value = readObject(row["value"], "value");
  if ("individual" in value) return { individual: readString(value, "individual") };
  if ("term" in value) return { term: readString(value, "term") };
  return {
    literal: readString(value, "literal"),
    datatype: readString(value, "datatype"),
    language: readNullableString(value, "language"),
  };
}
function readStatement(value: unknown): ServedStatement {
  const statement = readObject(value, "statement");
  return {
    number: readInteger(statement, "number"),
    key: readString(statement, "key"),
    note: readString(statement, "note"),
    subjects: strings(statement["subjects"], "subjects"),
    rows: readArray(statement["rows"], "rows", (item) => {
      const row = readObject(item, "row");
      return { subject: readString(row, "subject"), predicate: readString(row, "predicate"), value: readValue(row) };
    }),
    evidence: readArray(statement["evidence"], "evidence", readAnchor),
    anchors: readArray(statement["anchors"], "anchors", readAnchor),
    triples: strings(statement["triples"], "triples"),
  };
}

/** D's one regest projection (`dmw-regest-view/2`, M4), read as it is served: the view lays it out, nothing here does. */
export function readRegestView(value: unknown): ServedRegestView {
  const body = readObject(value, "regest");
  const document = readObject(body["document"], "document");
  return {
    format: readLiteral(body, "format", "dmw-regest-view/2"),
    document: { id: readString(document, "id"), version: readString(document, "version") },
    parts: readArray(body["parts"], "parts", readSource),
    results: readArray(body["results"], "results", (item) => {
      const result = readObject(item, "regest result");
      return {
        source: readString(result, "source"),
        revision: readString(result, "revision"),
        model: readString(result, "model"),
        view: readNullableString(result, "view"),
        statements: readArray(result["statements"], "statements", readStatement),
      };
    }),
    individuals: readArray(body["individuals"], "individuals", (item) => {
      const individual = readObject(item, "individual");
      return {
        key: readString(individual, "key"),
        view: readNullableString(individual, "view"),
        classes: strings(individual["classes"], "classes"),
        name: readNullableString(individual, "name"),
        words: readNullableString(individual, "words"),
        mentions: readArray(individual["mentions"], "mentions", readAnchor),
      };
    }),
    terms: readArray(body["terms"], "terms", (item) => {
      const term = readObject(item, "term");
      return {
        model: readString(term, "model"),
        iri: readString(term, "iri"),
        label: readNullableString(term, "label"),
        parents: strings(term["parents"], "parents"),
      };
    }),
  };
}

/**
 * A document's statements as the regest view reads them: `sources` (result keys, or `<thread>#<entry>` of a Run's draft
 * output) in any curation state, or, without, the results accepted on `document`; `assembled`: `sources` are the parts
 * of the vita `document`, served as the one result their assembly makes (W-14). The body carries a strong ETag and
 * `no-cache`, so the browser asks again each time and keeps an unchanged body.
 */
export function getRegest(
  project: string,
  document: string,
  sources: readonly string[] | null,
  assembled: boolean,
  signal?: AbortSignal,
): Promise<ServedRegestView> {
  const query = { document, sources: sources === null ? null : [...sources], assembled: assembled ? "true" : null };
  return requestJson({
    method: "GET",
    path: withQuery(`/projects/${encodeURIComponent(project)}/knowledge-data/regest-view`, query),
    signal,
    decodeResponse: readRegestView,
  });
}

import type { ApiSchema } from "../apiSchema";
import { requestJson, withQuery } from "../http/httpClient";
import { readArray, readInteger, readNullableInteger, readNullableString, readObject, readOneOf, readString } from "../http/jsonDecoding";
import type { InstanceStatement } from "./knowledgeDataDecoders";
import type { AcceptedResult } from "./lensDecoders";

export type RegestSource = ApiSchema<"RegestSource">;
export type RegestAnchor = ApiSchema<"RegestAnchor">;

/**
 * A document's recorded results as their graphs hold them (IM-DOCUMENTS): the text once, then each result. Read from
 * the server's one regest view (`dmw-regest-view/2`, M4) as the statements the browser's view still lays out itself;
 * P2 reads its individuals, rows and terms instead, and this mapping goes.
 */
export interface RecordedRegest {
  readonly sources: readonly RegestSource[];
  readonly results: readonly RecordedResult[];
  /** Every OA anchor outcome by statement key (`<result>#<number>`), for the Technical level. */
  readonly anchors: ReadonlyMap<string, readonly RegestAnchor[]>;
}

/** One recorded result, and whether it is accepted. */
export type RecordedResult = AcceptedResult & { readonly accepted: boolean };

const strings = (value: unknown) => readArray(value, "strings", (item) => readString({ item }, "item"));
function readSource(value: unknown): RegestSource {
  const source = readObject(value, "source");
  return { key: readString(source, "key"), text: readString(source, "text"), start: readNullableInteger(source, "start"), end: readNullableInteger(source, "end"), parents: strings(source["parents"]), kind: readNullableString(source, "kind"), ordinal: readNullableInteger(source, "ordinal"), segment_path: readNullableString(source, "segment_path") };
}
function readAnchor(value: unknown): RegestAnchor {
  const anchor = readObject(value, "anchor");
  return { target: readNullableString(anchor, "target"), source: readNullableString(anchor, "source"), start: readNullableInteger(anchor, "start"), end: readNullableInteger(anchor, "end"), quote: readNullableString(anchor, "quote"), status: readOneOf(anchor, "status", ["placed", "missing", "invalid", "ambiguous"]) };
}
export function readRecordedRegest(value: unknown, accepted: boolean): RecordedRegest {
  const body = readObject(value, "regest");
  const named = readObject(body["document"], "document");
  const document = `${readString(named, "id")}@${readString(named, "version")}`;
  const anchors = new Map<string, readonly RegestAnchor[]>();
  const results = readArray(body["results"], "results", (value) => {
    const result = readObject(value, "regest result");
    const source = readString(result, "source");
    const statements = readArray(result["statements"], "statements", (value): InstanceStatement => {
      const statement = readObject(value, "statement");
      const number = readInteger(statement, "number");
      anchors.set(`${source}#${String(number)}`, readArray(statement["anchors"], "anchors", readAnchor));
      const evidence = readArray(statement["evidence"], "evidence", readAnchor).map((anchor) => ({ segment: document, segmentIri: anchor.source ?? "", start: anchor.start ?? 0, end: anchor.end ?? 0, quote: anchor.quote ?? "" }));
      return { number, iri: readString(statement, "key"), note: readString(statement, "note"), triples: strings(statement["triples"]), evidence };
    });
    return { source, model: readString(result, "model"), accepted, statements };
  });
  return { sources: readArray(body["parts"], "parts", readSource), results, anchors };
}
/** The results accepted on `document`; the route without `sources` answers only those. */
export function getRegest(project: string, document: string, signal?: AbortSignal): Promise<RecordedRegest> {
  return requestJson({ method: "GET", path: withQuery(`/projects/${encodeURIComponent(project)}/knowledge-data/regest-view`, { document }), signal, decodeResponse: (value) => readRecordedRegest(value, true) });
}

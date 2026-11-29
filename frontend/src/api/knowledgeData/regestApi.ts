import type { ApiSchema } from "../apiSchema";
import { requestJson, withQuery } from "../http/httpClient";
import { readArray, readBoolean, readNullableInteger, readNullableString, readObject, readOneOf, readOptionalString, readString } from "../http/jsonDecoding";
import { readInstanceStatement } from "./knowledgeDataDecoders";
import type { AcceptedResult } from "./lensDecoders";

export type RegestSource = ApiSchema<"RegestSource">;
export type RegestAnchor = ApiSchema<"RegestAnchor">;

/** A document's recorded results as their graphs hold them (IM-DOCUMENTS): the text once, then each result. */
export interface RecordedRegest {
  readonly sources: readonly RegestSource[];
  readonly results: readonly RecordedResult[];
  /** Every OA anchor outcome by statement key (`<result>#<number>`), for the Technical level. */
  readonly anchors: ReadonlyMap<string, readonly RegestAnchor[]>;
}

/** One recorded result; `acceptedAt` (ISO 8601) while it is accepted, so a page older than it is stale. */
export type RecordedResult = AcceptedResult & { readonly accepted: boolean; readonly acceptedAt: string | null };

const strings = (value: unknown) => readArray(value, "strings", (item) => readString({ item }, "item"));
function readSource(value: unknown): RegestSource {
  const source = readObject(value, "source");
  return { key: readString(source, "key"), text: readString(source, "text"), start: readNullableInteger(source, "start"), end: readNullableInteger(source, "end"), parents: strings(source["parents"]), kind: readNullableString(source, "kind"), ordinal: readNullableInteger(source, "ordinal"), segment_path: readNullableString(source, "segment_path") };
}
function readAnchor(value: unknown): RegestAnchor {
  const anchor = readObject(value, "anchor");
  return { target: readNullableString(anchor, "target"), source: readNullableString(anchor, "source"), start: readNullableInteger(anchor, "start"), end: readNullableInteger(anchor, "end"), quote: readNullableString(anchor, "quote"), status: readOneOf(anchor, "status", ["placed", "missing", "invalid", "ambiguous"]) };
}
export function readRecordedRegest(value: unknown): RecordedRegest {
  const body = readObject(value, "regest");
  const anchors = new Map<string, readonly RegestAnchor[]>();
  const results = readArray(body["results"], "results", (value) => {
    const result = readObject(value, "regest result");
    const source = readString(result, "source");
    const statements = readArray(result["statements"], "statements", (value) => {
      const statement = readInstanceStatement(value);
      anchors.set(`${source}#${String(statement.number)}`, readArray(readObject(value, "statement")["anchors"], "anchors", readAnchor));
      return statement;
    });
    return { source, model: readString(result, "model"), accepted: readBoolean(result, "accepted"), acceptedAt: readOptionalString(result, "accepted_at") ?? null, statements };
  });
  return { sources: readArray(body["sources"], "sources", readSource), results, anchors };
}
export function getRegest(project: string, document: string, signal?: AbortSignal, sources: readonly string[] | null = null): Promise<RecordedRegest> {
  return requestJson({ method: "GET", path: withQuery(`/projects/${encodeURIComponent(project)}/knowledge-data/regest-view`, { document, sources }), signal, decodeResponse: readRecordedRegest });
}

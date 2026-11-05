import type { ApiSchema } from "../apiSchema";
import { jsonBody, requestJson } from "../http/httpClient";
import { readArray, readNullableInteger, readNullableString, readObject, readOneOf, readString } from "../http/jsonDecoding";

export type RegestView = ApiSchema<"RegestView">;
export type RegestDocument = ApiSchema<"RegestDocumentBody">;
type Triple = RegestView["triples"][number];
type Term = Triple["object"];
const iri = (value: unknown) => ({ value: readString(readObject(value, "IRI"), "value") });
const strings = (value: unknown) => readArray(value, "strings", (item) => readString({ item }, "item"));
function term(value: unknown): Term {
  const row = readObject(value, "RDF term");
  if ("lexical_form" in row) return { lexical_form: readString(row, "lexical_form"), datatype: iri(row["datatype"]), language: readNullableString(row, "language") };
  return "label" in row ? { label: readString(row, "label") } : iri(row);
}
function triple(value: unknown): Triple {
  const row = readObject(value, "triple");
  const subject = readObject(row["subject"], "subject");
  return { subject: "label" in subject ? { label: readString(subject, "label") } : iri(subject), predicate: iri(row["predicate"]), object: term(row["object"]) };
}
export function readRegest(value: unknown): RegestView {
  const row = readObject(value, "regest");
  return {
    sources: readArray(row["sources"], "sources", (value) => {
      const source = readObject(value, "source");
      return { key: readString(source, "key"), text: readString(source, "text"), start: readNullableInteger(source, "start"), end: readNullableInteger(source, "end"), parents: strings(source["parents"]) };
    }),
    nodes: readArray(row["nodes"], "nodes", (value) => {
      const node = readObject(value, "node");
      return {
        key: readString(node, "key"), label: readNullableString(node, "label"), classes: strings(node["classes"]),
        roles: readArray(node["roles"], "roles", (role) => readOneOf({ role }, "role", ["statement", "part"])),
        members: readArray(node["members"], "members", triple),
        anchors: readArray(node["anchors"], "anchors", (value) => {
          const anchor = readObject(value, "anchor");
          return { target: readNullableString(anchor, "target"), source: readNullableString(anchor, "source"), start: readNullableInteger(anchor, "start"), end: readNullableInteger(anchor, "end"), quote: readNullableString(anchor, "quote"), status: readOneOf(anchor, "status", ["placed", "missing", "invalid", "ambiguous"]) };
        }),
      };
    }),
    relations: readArray(row["relations"], "relations", (value) => {
      const edge = readObject(value, "relation");
      return { source: readString(edge, "source"), predicate: readString(edge, "predicate"), target: readString(edge, "target"), label: readNullableString(edge, "label") };
    }),
    triples: readArray(row["triples"], "triples", triple),
    labels: readArray(row["labels"], "labels", (value): [string, string] => {
      const pair = readArray(value, "label pair", (item) => readString({ item }, "item"));
      return [readString({ key: pair[0] }, "key"), readString({ label: pair[1] }, "label")];
    }),
  };
}
export function getRegest(project: string, input: ApiSchema<"RecordedRegestInput"> | ApiSchema<"TurtleRegestInput">, signal?: AbortSignal): Promise<RegestDocument> {
  return requestJson({ method: "POST", path: `/projects/${encodeURIComponent(project)}/knowledge-data/regest-view`, body: jsonBody(input), signal, decodeResponse: (value) => ({ views: readArray(readObject(value, "regest document")["views"], "views", (value) => {
    const item = readObject(value, "regest result");
    return { source: readNullableString(item, "source"), view: readRegest(item["view"]) };
  }) }) });
}

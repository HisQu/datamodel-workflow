import { requestJson } from "../http/httpClient";
import { isJsonObject, readObject, readOneOf, readString, type JsonObject } from "../http/jsonDecoding";
import { ITEM_KINDS, type ItemKind } from "./reviewDecoders";
import { readableJsonText } from "../../shared/formatting/readableJson";

/**
 * One project item at one exact version (`GET /content/items/{version ref}`): an ontology
 * module, shapes, a competency question, a few-shot example or a definition. The web app
 * shows it as its stored text: canonical Turtle, or the content as formatted JSON.
 */
export interface ItemVersion {
  readonly reference: string;
  readonly itemId: string;
  readonly kind: ItemKind;
  readonly name: string;
  readonly text: string;
  readonly textIsTurtle: boolean;
  /** The content of a process definition (prompt, skill, artifact, …), as stored. */
  readonly definition: JsonObject | null;
}

export function getItemVersion(reference: string, signal?: AbortSignal): Promise<ItemVersion> {
  return requestJson({
    method: "GET",
    path: `/content/items/${encodeURIComponent(reference).replaceAll("%40", "@")}`,
    signal,
    decodeResponse: (body) => {
      const item = readObject(body, "item version");
      const rdf = item["rdf"] === null || item["rdf"] === undefined ? null : readObject(item["rdf"], "RDF item");
      const content = item["competency_question"] ?? item["few_shot_example"] ?? item["definition"] ?? null;
      const itemReference = readString(item, "reference");
      return {
        reference: itemReference,
        itemId: itemReference.split("@")[0] ?? itemReference,
        kind: readOneOf(item, "kind", ITEM_KINDS),
        name: readString(item, "name"),
        text: rdf !== null ? readString(rdf, "turtle") : readableJsonText(content),
        textIsTurtle: rdf !== null,
        definition: isJsonObject(item["definition"]) ? item["definition"] : null,
      };
    },
  });
}

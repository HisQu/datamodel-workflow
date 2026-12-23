import { enumMembers, type ApiSchema } from "../apiSchema";
import { JsonContractError, readArray, readObject, readOneOf, readString, type JsonObject } from "../http/jsonDecoding";
import type { DataTypeRef } from "./workflowsApi";
import { requestJson } from "../http/httpClient";
import { readDeclaredNamespace, readTermCard, type DeclaredNamespace, type TermCard } from "./ontologyApi";
import { itemPath } from "./processItemsApi";

/**
 * How a value of one type is entered, chosen and shown, as module B decides it (ADR-0032 D8):
 * its own view, else its nearest ancestor's, else its base's. The web app renders the named
 * view and decides none of this; a view never widens what an input accepts.
 */
export type EditView = ApiSchema<"EditView">;
export type PickView = ApiSchema<"PickView">;
export type InspectView = ApiSchema<"InspectView">;
export type PresentationVia = ApiSchema<"PresentationVia">;

export interface ResolvedView<View extends string> {
  readonly view: View;
  /** The class the view was built for. */
  readonly target: string;
  readonly via: PresentationVia;
  /** The ancestors with a view that tied, where the base's view or a preference settled it. */
  readonly tied: readonly string[];
}

export interface TypePresentation {
  readonly type: string;
  readonly edit: ResolvedView<EditView> | null;
  readonly pick: ResolvedView<PickView> | null;
  readonly inspect: ResolvedView<InspectView> | null;
}

const EDIT_VIEWS = enumMembers<EditView>({ checkbox: true, integer: true, number: true, text: true });
export const PICK_VIEWS = enumMembers<PickView>({ library: true, llm_route: true, result: true });
const INSPECT_VIEWS = enumMembers<InspectView>({ thread_binding: true, item: true });
const VIA = enumMembers<PresentationVia>({ own: true, ancestor: true, base: true });

/** `object[member]`: a view module B resolved, or `null` where it resolved none. Absent is a contract error, so an
 * answer from a server that serves no views offers a reload instead of reading as "no view". */
export function readResolvedView<View extends string>(
  object: JsonObject,
  member: string,
  views: readonly View[],
): ResolvedView<View> | null {
  if (!(member in object)) throw new JsonContractError(`Expected "${member}" to be a resolved view or null.`);
  const value = object[member];
  if (value === null) return null;
  const resolved = readObject(value, "resolved view");
  return {
    view: readOneOf(resolved, "view", views),
    target: readString(resolved, "target"),
    via: readOneOf(resolved, "via", VIA),
    tied: readArray(resolved["tied"], "tied classes", (iri) => readString({ iri }, "iri")),
  };
}

export function readTypePresentation(value: unknown): TypePresentation {
  const presentation = readObject(value, "type presentation");
  return {
    type: readString(presentation, "type"),
    edit: readResolvedView(presentation, "edit", EDIT_VIEWS),
    pick: readResolvedView(presentation, "pick", PICK_VIEWS),
    inspect: readResolvedView(presentation, "inspect", INSPECT_VIEWS),
  };
}

/** What module B said of `type`; `null` from an answer that names it not. */
export function presentationOf(type: DataTypeRef, presentations: readonly TypePresentation[]): TypePresentation | null {
  return presentations.find((presentation) => presentation.type === type.type) ?? null;
}

/** The field each single-valued accepted type is entered in. */
export function editViewsOf(
  accepts: readonly DataTypeRef[],
  presentations: readonly TypePresentation[],
): ReadonlySet<EditView> {
  return new Set(
    accepts.filter((type) => !type.many).flatMap((type) => presentationOf(type, presentations)?.edit?.view ?? []),
  );
}

/** The picker each single-valued accepted type is chosen with. */
export function pickViewsOf(
  accepts: readonly DataTypeRef[],
  presentations: readonly TypePresentation[],
): ReadonlySet<PickView> {
  return new Set(
    accepts.filter((type) => !type.many).flatMap((type) => presentationOf(type, presentations)?.pick?.view ?? []),
  );
}

export type ItemViewer = ApiSchema<"ItemViewer">;
const ITEM_VIEWERS = enumMembers<ItemViewer>({
  stored_text: true,
  markdown: true,
  tool_script: true,
  artifact_content: true,
  data_model: true,
  question: true,
  label_list: true,
});

/** The viewer module B names for an exact item version's page (#287); the page decides none. */
export function getItemViewer(reference: string, signal?: AbortSignal): Promise<ItemViewer> {
  return requestJson({
    method: "GET",
    path: `${itemPath(reference)}/presentation`,
    signal,
    decodeResponse: (body) => readOneOf(readObject(body, "item presentation"), "view", ITEM_VIEWERS),
  });
}

/** One graph's own terms at the exact item version read, read without a project (#287's data-model viewer). */
export interface ItemTerms {
  readonly reference: string;
  readonly terms: readonly TermCard[];
  readonly namespaces: readonly DeclaredNamespace[];
}

function readItemTerms(body: unknown): ItemTerms {
  const read = readObject(body, "item terms");
  return {
    reference: readString(read, "reference"),
    terms: readArray(read["terms"], "terms", readTermCard),
    namespaces: readArray(read["namespaces"], "namespaces", readDeclaredNamespace),
  };
}

/** The terms an exact ontology module or shapes graph declares on its own, as the Data model page lists them. */
export function listItemTerms(reference: string, signal?: AbortSignal): Promise<ItemTerms> {
  return requestJson({ method: "GET", path: `${itemPath(reference)}/terms`, signal, decodeResponse: readItemTerms });
}

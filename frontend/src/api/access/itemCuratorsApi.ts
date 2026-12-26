import type { ApiSchema } from "../apiSchema";
import { jsonBody, requestJson, requestWithoutContent } from "../http/httpClient";
import { readArray, readObject, readString } from "../http/jsonDecoding";
import type { ItemCuration } from "./accessModel";

/**
 * Curators of one item each (accounts.md, "Assign, list, remove item curators"). Curating a whole
 * kind is a group's. Anyone who reads the project reads them; the server checks who may assign.
 */
export interface ItemCurator extends ItemCuration {
  readonly assignmentId: string;
  readonly userId: string;
}

/** Every one-item curator of the project. */
export function listItemCurators(projectId: string, signal?: AbortSignal): Promise<readonly ItemCurator[]> {
  return requestJson({
    method: "GET",
    path: curatorsPath(projectId),
    signal,
    decodeResponse: (body) => readArray(body, "item curators", decodeItemCurator),
  });
}

/** Makes someone who may view the project the curator of one item. */
export function assignItemCurator(projectId: string, userId: string, item: ItemCuration): Promise<ItemCurator> {
  const body = {
    user_id: userId,
    item_kind: item.itemKind,
    item_id: item.itemId,
  } satisfies ApiSchema<"CuratorAssignmentBody-Input">;
  return requestJson({
    method: "POST",
    path: curatorsPath(projectId),
    body: jsonBody(body),
    decodeResponse: decodeItemCurator,
  });
}

export function removeItemCurator(projectId: string, assignmentId: string): Promise<void> {
  return requestWithoutContent({
    method: "DELETE",
    path: `${curatorsPath(projectId)}/${encodeURIComponent(assignmentId)}`,
  });
}

function curatorsPath(projectId: string): `/${string}` {
  return `/projects/${encodeURIComponent(projectId)}/curators`;
}

function decodeItemCurator(response: unknown): ItemCurator {
  const assignment = readObject(response, "item curator");
  return {
    assignmentId: readString(assignment, "id"),
    userId: readString(assignment, "user_id"),
    itemKind: readString(assignment, "item_kind"),
    itemId: readString(assignment, "item_id"),
  };
}

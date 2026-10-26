import type { ApiSchema } from "./apiSchema";
import { jsonBody, requestJson, requestWithoutContent } from "./http/httpClient";
import { readArray, readNullableString, readObject, readString } from "./http/jsonDecoding";

/**
 * Who curates what in a project (FR-ACCESS-3): every item of a kind, or one item. Read by
 * the review's "ask someone" and the project settings; changed by those who may manage
 * curators. Routes: `server/src/dmw/api/routes/accounts/projects.py`.
 */

export interface CuratorAssignment {
  readonly assignmentId: string;
  readonly userId: string;
  readonly itemKind: string;
  /** `null`: every item of the kind. */
  readonly itemId: string | null;
}

export function listCuratorAssignments(projectId: string, signal?: AbortSignal): Promise<readonly CuratorAssignment[]> {
  return requestJson({ method: "GET", path: curatorsPath(projectId), signal, decodeResponse: (body) => readArray(body, "curator assignments", decodeAssignment) });
}

/** Makes a member curator of every item of a kind. */
export function assignKindCurator(projectId: string, userId: string, itemKind: string): Promise<CuratorAssignment> {
  const body = { user_id: userId, item_kind: itemKind, item_id: null } satisfies ApiSchema<"CuratorAssignmentBody-Input">;
  return requestJson({ method: "POST", path: curatorsPath(projectId), body: jsonBody(body), decodeResponse: decodeAssignment });
}

export function removeCuratorAssignment(projectId: string, assignmentId: string): Promise<void> {
  return requestWithoutContent({ method: "DELETE", path: `${curatorsPath(projectId)}/${encodeURIComponent(assignmentId)}` });
}

function curatorsPath(projectId: string): `/${string}` {
  return `/projects/${encodeURIComponent(projectId)}/curators`;
}

function decodeAssignment(item: unknown): CuratorAssignment {
  const assignment = readObject(item, "curator assignment");
  return {
    assignmentId: readString(assignment, "id"),
    userId: readString(assignment, "user_id"),
    itemKind: readString(assignment, "item_kind"),
    itemId: readNullableString(assignment, "item_id"),
  };
}

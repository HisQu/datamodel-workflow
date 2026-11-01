import { requestJson } from "./http/httpClient";
import { readArray, readNullableString, readObject, readString } from "./http/jsonDecoding";

/**
 * The item curators of a project (FR-ACCESS-3): one person, one item. Curating a whole kind is
 * a group's Curate grant (accounts.md GS-2). Read by the review's "ask someone". Routes:
 * `server/src/dmw/api/routes/accounts/projects.py`.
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

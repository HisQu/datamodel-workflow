import { enumMembers, type ApiSchema } from "./apiSchema";
import { requestJson, withQuery } from "./http/httpClient";
import {
  readArray,
  readBoolean,
  readNullableString,
  readObject,
  readOneOf,
  readString,
  type JsonObject,
} from "./http/jsonDecoding";
import { PROJECT_RULE_NAMES, type ProjectRuleName } from "./projectRulesApi";
import type { ProjectRole } from "./projectsApi";

/**
 * Which project permissions existed when (Q-67): grants and revocations of memberships, roles
 * and curations, and rule changes with their reason (PS-1), for project administrators. Routes:
 * `server/src/dmw/api/routes/accounts/permission_history.py`.
 */

export type PermissionChange = ApiSchema<"PermissionChange">;

export const PERMISSION_CHANGES = enumMembers<PermissionChange>({
  membership_granted: true,
  project_role_changed: true,
  membership_revoked: true,
  curation_granted: true,
  curation_revoked: true,
  project_setting_changed: true,
});

const PROJECT_ROLES = enumMembers<ProjectRole>({ reader: true, contributor: true, project_administrator: true });

export interface HistoryPerson {
  readonly userId: string;
  /** `null` when the account no longer exists. */
  readonly displayName: string | null;
}

export interface PermissionEvent {
  readonly eventId: string;
  readonly change: PermissionChange;
  /** Whose permission changed; `null` for a rule change, which concerns everyone. */
  readonly person: HistoryPerson | null;
  readonly role: ProjectRole | null;
  readonly itemKind: string | null;
  /** `null` with an item kind: every item of that kind. */
  readonly itemId: string | null;
  /** `null` for an event rebuilt from records older than the history. */
  readonly actor: HistoryPerson | null;
  /** ISO 8601. */
  readonly at: string;
  readonly reconstructed: boolean;
  /** For a rule change: which rule, its new value and why. */
  readonly rule: { readonly name: ProjectRuleName; readonly value: string; readonly reason: string } | null;
}

const HISTORY_LIMIT = 200;

/** The project's newest events, oldest first. */
export function listPermissionHistory(projectId: string, signal?: AbortSignal): Promise<readonly PermissionEvent[]> {
  return requestJson({
    method: "GET",
    path: withQuery(`/projects/${encodeURIComponent(projectId)}/permission-history`, { limit: HISTORY_LIMIT }),
    signal,
    decodeResponse: (body) => readArray(body, "permission history", (item) => decodeEvent(readObject(item, "event"))),
  });
}

function decodeEvent(event: JsonObject): PermissionEvent {
  const role = readNullableString(event, "role");
  const ruleName = readNullableString(event, "setting_name");
  return {
    eventId: readString(event, "id"),
    change: readOneOf(event, "change", PERMISSION_CHANGES),
    person: event["user"] === null ? null : decodePerson(readObject(event["user"], "user")),
    role: role === null ? null : readOneOf(event, "role", PROJECT_ROLES),
    itemKind: readNullableString(event, "item_kind"),
    itemId: readNullableString(event, "item_id"),
    actor: event["actor"] === null ? null : decodePerson(readObject(event["actor"], "actor")),
    at: readString(event, "at"),
    reconstructed: readBoolean(event, "reconstructed"),
    rule:
      ruleName === null
        ? null
        : {
            name: readOneOf(event, "setting_name", PROJECT_RULE_NAMES),
            value: readNullableString(event, "setting_value") ?? "",
            reason: readNullableString(event, "reason") ?? "",
          },
  };
}

export function decodePerson(person: JsonObject): HistoryPerson {
  return { userId: readString(person, "user_id"), displayName: readNullableString(person, "display_name") };
}

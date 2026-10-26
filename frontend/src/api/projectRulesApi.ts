import { enumMembers, type ApiSchema } from "./apiSchema";
import { jsonBody, requestJson } from "./http/httpClient";
import { readArray, readBoolean, readNullableInteger, readObject, readOneOf, readString, type JsonObject } from "./http/jsonDecoding";
import { decodePerson, type HistoryPerson } from "./permissionHistoryApi";

/**
 * A project's rules (accounts.md PS-1): each with its value, the values it takes, its
 * installation default and its last change, and the installation's switches.
 * Route: `server/src/dmw/api/routes/accounts/project_settings.py`.
 */

export type ProjectRuleName = ApiSchema<"ProjectSettingName">;

export const PROJECT_RULE_NAMES = enumMembers<ProjectRuleName>({ executable_items_require_second_reviewer: true });

export interface RuleChange {
  /** `null` for a change older than its actor's account. */
  readonly actor: HistoryPerson | null;
  /** ISO 8601. */
  readonly at: string;
  readonly reason: string;
}

export interface ProjectRule {
  readonly name: ProjectRuleName;
  readonly value: string;
  readonly installationDefault: string;
  /** The values the rule takes, in the order a choice lists them. */
  readonly allowedValues: readonly string[];
  /** `null` while the rule has never been changed in this project. */
  readonly lastChange: RuleChange | null;
}

/** What the installation sets for every project, read-only on the settings page (PS-4). */
export interface InstallationSwitches {
  readonly membersCreateProjects: boolean;
  /** `null`: no limit. */
  readonly memberProjectLimit: number | null;
  readonly creatorCurates: boolean;
}

export interface ProjectRules {
  readonly rules: readonly ProjectRule[];
  readonly installation: InstallationSwitches;
}

export function readProjectRules(projectId: string, signal?: AbortSignal): Promise<ProjectRules> {
  return requestJson({ method: "GET", path: settingsPath(projectId), signal, decodeResponse: decodeRules });
}

/** Changes one rule; the reason is required and kept in the permission history. */
export function changeProjectRule(projectId: string, name: ProjectRuleName, value: string, reason: string): Promise<ProjectRules> {
  const body = { value, reason } satisfies ApiSchema<"SettingChangeRequestBody">;
  return requestJson({ method: "PUT", path: `${settingsPath(projectId)}/${encodeURIComponent(name)}`, body: jsonBody(body), decodeResponse: decodeRules });
}

function settingsPath(projectId: string): `/${string}` {
  return `/projects/${encodeURIComponent(projectId)}/settings`;
}

function decodeRules(body: unknown): ProjectRules {
  const settings = readObject(body, "project settings");
  const installation = readObject(settings["installation"], "installation switches");
  return {
    rules: readArray(settings["rules"], "project rules", (item) => decodeRule(readObject(item, "project rule"))),
    installation: {
      membersCreateProjects: readBoolean(installation, "members_create_projects"),
      memberProjectLimit: readNullableInteger(installation, "member_project_limit"),
      creatorCurates: readBoolean(installation, "creator_curates"),
    },
  };
}

function decodeRule(rule: JsonObject): ProjectRule {
  const change = rule["last_change"];
  return {
    name: readOneOf(rule, "name", PROJECT_RULE_NAMES),
    value: readString(rule, "value"),
    installationDefault: readString(rule, "installation_default"),
    allowedValues: readArray(rule["allowed_values"], "allowed values", (value) => readString({ value }, "value")),
    lastChange: change === null || change === undefined ? null : decodeChange(readObject(change, "last rule change")),
  };
}

function decodeChange(change: JsonObject): RuleChange {
  const actor = change["actor"];
  return {
    actor: actor === null || actor === undefined ? null : decodePerson(readObject(actor, "rule change actor")),
    at: readString(change, "at"),
    reason: readString(change, "reason"),
  };
}

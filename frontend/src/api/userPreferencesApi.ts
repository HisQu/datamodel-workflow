import { enumMembers, type ApiSchema } from "./apiSchema";
import { jsonBody, requestJson } from "./http/httpClient";
import { readObject, readOneOf } from "./http/jsonDecoding";

/**
 * The signed-in user's own settings, kept with their account (accounts.md, As built: each
 * user's view settings): the same on every device. A change names only the settings it
 * changes. Besides views, what becomes of the memories their agents save for them alone
 * (ADR-0031 D5, "user settings").
 */

export type WorkflowGraphDensity = ApiSchema<"WorkflowGraphDensity">;

export const WORKFLOW_GRAPH_DENSITIES = enumMembers<WorkflowGraphDensity>({ compact: true, standard: true, detailed: true });

export type PersonalMemoryPolicy = ApiSchema<"PersonalMemoryPolicy">;

export const PERSONAL_MEMORY_POLICIES = enumMembers<PersonalMemoryPolicy>({ keep: true, confirm: true, off: true });

export interface UserPreferences {
  readonly workflowGraphDensity: WorkflowGraphDensity;
  readonly personalMemoryPolicy: PersonalMemoryPolicy;
}

export type UserPreferencesChange = Partial<UserPreferences>;

/** What an account without stored settings reads as; the server's defaults. */
export const DEFAULT_USER_PREFERENCES: UserPreferences = { workflowGraphDensity: "standard", personalMemoryPolicy: "keep" };

const PATH = "/accounts/users/me/preferences";

function decodePreferences(body: unknown): UserPreferences {
  const preferences = readObject(body, "view settings");
  return {
    workflowGraphDensity: readOneOf(preferences, "workflow_graph_density", WORKFLOW_GRAPH_DENSITIES),
    personalMemoryPolicy: readOneOf(preferences, "personal_memory_policy", PERSONAL_MEMORY_POLICIES),
  };
}

export function readUserPreferences(signal?: AbortSignal): Promise<UserPreferences> {
  return requestJson({ method: "GET", path: PATH, signal, decodeResponse: decodePreferences });
}

export function changeUserPreferences(change: UserPreferencesChange): Promise<UserPreferences> {
  const body: ApiSchema<"UserPreferencesChangeBody"> = {
    ...(change.workflowGraphDensity === undefined ? {} : { workflow_graph_density: change.workflowGraphDensity }),
    ...(change.personalMemoryPolicy === undefined ? {} : { personal_memory_policy: change.personalMemoryPolicy }),
  };
  return requestJson({ method: "PATCH", path: PATH, body: jsonBody(body), decodeResponse: decodePreferences });
}

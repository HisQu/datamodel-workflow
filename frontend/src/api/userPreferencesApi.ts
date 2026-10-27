import { enumMembers, type ApiSchema } from "./apiSchema";
import { jsonBody, requestJson } from "./http/httpClient";
import { readBoolean, readObject, readOneOf } from "./http/jsonDecoding";

/**
 * The signed-in user's own view settings, kept with their account (accounts.md, As built:
 * each user's view settings): the same on every device. A change names only the settings
 * it changes.
 */

export type WorkflowGraphDensity = ApiSchema<"WorkflowGraphDensity">;

export const WORKFLOW_GRAPH_DENSITIES = enumMembers<WorkflowGraphDensity>({ compact: true, standard: true, detailed: true });

export interface UserPreferences {
  readonly workflowGraphDensity: WorkflowGraphDensity;
  /** Whether help opens in its own tab, or in place of the page (web-app.md WA-6). */
  readonly openHelpInNewTab: boolean;
}

export type UserPreferencesChange = Partial<UserPreferences>;

/** What an account without stored settings reads as; the server's defaults. */
export const DEFAULT_USER_PREFERENCES: UserPreferences = { workflowGraphDensity: "standard", openHelpInNewTab: true };

const PATH = "/accounts/users/me/preferences";

function decodePreferences(body: unknown): UserPreferences {
  const preferences = readObject(body, "view settings");
  return {
    workflowGraphDensity: readOneOf(preferences, "workflow_graph_density", WORKFLOW_GRAPH_DENSITIES),
    openHelpInNewTab: readBoolean(preferences, "open_help_in_new_tab"),
  };
}

export function readUserPreferences(signal?: AbortSignal): Promise<UserPreferences> {
  return requestJson({ method: "GET", path: PATH, signal, decodeResponse: decodePreferences });
}

export function changeUserPreferences(change: UserPreferencesChange): Promise<UserPreferences> {
  const body: ApiSchema<"UserPreferencesChangeBody"> = {
    ...(change.workflowGraphDensity === undefined ? {} : { workflow_graph_density: change.workflowGraphDensity }),
    ...(change.openHelpInNewTab === undefined ? {} : { open_help_in_new_tab: change.openHelpInNewTab }),
  };
  return requestJson({ method: "PATCH", path: PATH, body: jsonBody(body), decodeResponse: decodePreferences });
}

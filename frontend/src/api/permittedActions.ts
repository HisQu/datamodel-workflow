import { enumMembers, type ApiSchema } from "./apiSchema";
import { readArray, readOneOf } from "./http/jsonDecoding";

/**
 * An action of the server's permission table (`docs/components/accounts.md`, `Action`), on the
 * installation, a project or an item. The server lists the ones the user may take, for showing
 * or hiding controls (UX-12).
 */
export type PermittedAction = ApiSchema<"Action">;

const PERMITTED_ACTIONS = enumMembers<PermittedAction>({
  create_project: true,
  manage_accounts: true,
  read_project: true,
  comment: true,
  propose_change: true,
  manage_members: true,
  manage_curators: true,
  manage_project_settings: true,
  review_change: true,
  read_repository: true,
  push_repository: true,
  make_release: true,
  keep_project_memory: true,
  edit_project_memory: true,
  approve_project_memory: true,
  manage_server_keys: true,
  use_server_keys: true,
  manage_installation: true,
  report_problem: true,
  delete_project: true,
  manage_deleted_projects: true,
});

/** Decode a `permitted_actions` list of a server response. */
export function readPermittedActions(value: unknown): ReadonlySet<PermittedAction> {
  return new Set(readArray(value, "permitted actions", (action) => readOneOf({ action }, "action", PERMITTED_ACTIONS)));
}

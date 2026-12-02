import type { PermissionProfileConfiguration } from "./generated/connectorConfiguration.js";

/**
 * The default permission profile (connector.md CN-8; Q-46, decided): DMW's tools only, a
 * fresh empty folder per session, every local permission denied. Reviewed item tools run,
 * each in its own empty run folder, without access to the user's folders (Q-81: folder
 * access is the PC owner's opt-in). It exists even when connector.toml names no profile;
 * the user may redefine it. Its name is the protocol's (threads.md T-3a), generated here.
 */
export { defaultPermissionProfileName } from "./generated/defaultPermissionProfile.js";

export const defaultPermissionProfile: PermissionProfileConfiguration = {
  workspace: "",
  read: "deny",
  write: "deny",
  execute: "sandboxed",
  fetch: "deny",
  skill_servers: [],
  item_tools: "allow",
  item_tools_workspace: "none",
};

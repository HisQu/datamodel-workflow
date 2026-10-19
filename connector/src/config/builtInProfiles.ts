import type { PermissionProfileConfiguration } from "./generated/connectorConfiguration.js";

/**
 * The default permission profile (connector.md CN-8, the Q-24 proposal): DMW's tools only,
 * a fresh empty folder per session, every local permission denied. It exists even when
 * connector.toml names no profile; the user may redefine it.
 */
export const defaultPermissionProfileName = "dmw_tools_only";

export const defaultPermissionProfile: PermissionProfileConfiguration = {
  workspace: "",
  read: "deny",
  write: "deny",
  execute: "deny",
  fetch: "deny",
  skill_servers: [],
};

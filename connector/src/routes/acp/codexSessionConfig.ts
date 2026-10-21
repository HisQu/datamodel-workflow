import type { PermissionProfileConfiguration } from "../../config/generated/connectorConfiguration.js";

/**
 * Codex's own tools, held to the turn's permission profile (found in a process campaign,
 * 2026-10-20). Codex does not ask `session/request_permission` before a command that its
 * sandbox allows: in `read-only` mode it read the user's repository and ran Python while
 * the profile said `read`, `execute` = deny. With the user's profile it also brings its
 * own apps, computer and browser use and sub-agents, which DMW neither sees nor governs.
 * codex-acp merges the JSON in `CODEX_CONFIG` into every session's configuration, so the
 * connector switches those tools off there. Keys are Codex configuration paths (checked
 * with `codex features list`, Codex 0.160.1 in codex-acp 2.2.2).
 */
export const codexAdapter = "@agentclientprotocol/codex-acp";
export const codexConfigVariable = "CODEX_CONFIG";

/** Codex tools that act outside DMW's tools and the profile's rules, off in every DMW turn. */
const alwaysOff = ["apps", "plugins", "computer_use", "browser_use", "in_app_browser", "multi_agent", "goals", "image_generation"] as const;
/** Codex tools that run commands or code on the PC: off unless the profile allows `execute`. */
const executing = ["shell_tool", "unified_exec", "code_mode_host"] as const;

export interface CodexSessionConfig {
  readonly features: Readonly<Record<string, boolean>>;
  readonly web_search?: "disabled";
}

/** The Codex configuration for a session under `profile`; pure. */
export function codexSessionConfig(profile: PermissionProfileConfiguration): CodexSessionConfig {
  const off = profile.execute === "deny" ? [...alwaysOff, ...executing] : alwaysOff;
  const features = Object.fromEntries(off.map((feature) => [feature, false]));
  return profile.fetch === "deny" ? { features, web_search: "disabled" } : { features };
}

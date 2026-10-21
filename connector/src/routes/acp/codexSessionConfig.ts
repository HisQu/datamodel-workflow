import type { PermissionProfileConfiguration } from "../../config/generated/connectorConfiguration.js";
import { codexAdapter } from "./adapterLaunch.js";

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
export { codexAdapter };
export const codexConfigVariable = "CODEX_CONFIG";

/** Codex tools that act outside DMW's tools and the profile's rules, off in every DMW turn. */
const alwaysOff = ["apps", "plugins", "computer_use", "browser_use", "in_app_browser", "multi_agent", "goals", "image_generation"] as const;
/** Codex tools that run commands or code on the PC: off unless the profile allows `execute`. */
const executing = ["shell_tool", "unified_exec", "code_mode_host"] as const;

/** A user's MCP server switched off for the session (agent-profiles.md AP-5). */
type ServerSwitch = `mcp_servers.${string}.enabled`;

export interface CodexSessionConfig {
  readonly features: Readonly<Record<string, boolean>>;
  readonly web_search?: "disabled";
  /** Codex never writes memories from a DMW turn (AP-4). */
  readonly memories: { readonly generate_memories: false };
  readonly [serverSwitch: ServerSwitch]: false;
}

/**
 * The Codex configuration for a session under `profile`, with the user's unticked MCP
 * servers switched off; pure. Each switch is a dotted key: codex-acp replaces the whole
 * `mcp_servers` table of `CODEX_CONFIG` with the session's servers (DMW's), and Codex
 * reads a dotted key as the path into the user's own table.
 */
export function codexSessionConfig(profile: PermissionProfileConfiguration, untickedServers: readonly string[] = []): CodexSessionConfig {
  const off = profile.execute === "deny" ? [...alwaysOff, ...executing] : alwaysOff;
  const features = Object.fromEntries(off.map((feature) => [feature, false]));
  const switches = Object.fromEntries(untickedServers.map((name): [ServerSwitch, false] => [`mcp_servers.${name}.enabled`, false]));
  const config: CodexSessionConfig = { features, memories: { generate_memories: false }, ...switches };
  return profile.fetch === "deny" ? { ...config, web_search: "disabled" } : config;
}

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
 * with `codex features list`, Codex 0.160.1 in codex-acp 2.2.2; each still there in 0.171.0, 25 Nov, and
 * in 0.177.4, 14 Dec, whose config validation also takes `agents`, `memories` and `web_search`).
 */
export { codexAdapter };
export const codexConfigVariable = "CODEX_CONFIG";

/**
 * Codex tools that act outside DMW's tools and the profile's rules, off in every DMW turn. `memories`
 * too (agent-profiles.md AP-4): with only `memories.generate_memories = false`, Codex 0.160.1 still ran
 * its memory consolidation during a DMW turn and wrote into the folder's memories (live check
 * dmw-c1p9-livecheck-b77fa6d2-1, 7 Nov). DMW's own profile is one folder for every project on the PC,
 * so its memories would carry one project into another; the person's own would keep project text.
 */
const alwaysOff = ["apps", "plugins", "computer_use", "browser_use", "in_app_browser", "multi_agent", "multi_agent_v2", "goals", "image_generation", "memories"] as const;
/** Codex tools that run commands or code on the PC: off unless the session may run programs (`commandsAllowed`). */
const executing = ["shell_tool", "unified_exec", "code_mode_host"] as const;

/** A user's MCP server switched off for the session (agent-profiles.md AP-5). */
type ServerSwitch = `mcp_servers.${string}.enabled`;

export interface CodexSessionConfig {
  readonly features: Readonly<Record<string, boolean>>;
  /**
   * Codex neither uses nor generates memories in a DMW turn (AP-4). The feature alone is not enough:
   * with `features.memories = false`, Codex 0.160.1 still put the memory summary into the turn and pointed
   * the model at its memories folder (live check dmw-c1p9-codexmem-fix-e049a141-1, 7 Nov).
   */
  readonly memories: { readonly generate_memories: false; readonly use_memories: false };
  /**
   * No sub-agents (AP-4). `features.multi_agent` and `multi_agent_v2` stop the user's own opt-in, but Codex 0.171.0
   * also picks sub-agents (v2) for an LLM whose catalogue entry asks for them, such as gpt-6.2-sol; `agents.enabled`
   * stops that (Sol review of connector 0.1.15, S1; keys accepted by `codex --strict-config` 0.171.0, 2 Dec).
   */
  readonly agents: { readonly enabled: false };
  readonly web_search?: "disabled";
  readonly [serverSwitch: ServerSwitch]: false;
}

/**
 * The Codex configuration for a session under `profile`, with the user's unticked MCP
 * servers switched off; pure. Each switch is a dotted key: codex-acp replaces the whole
 * `mcp_servers` table of `CODEX_CONFIG` with the session's servers (DMW's), and Codex
 * reads a dotted key as the path into the user's own table.
 */
export function codexSessionConfig(profile: PermissionProfileConfiguration, untickedServers: readonly string[] = [], runsPrograms = profile.execute === "allow"): CodexSessionConfig {
  const off = runsPrograms ? alwaysOff : [...alwaysOff, ...executing];
  const features = Object.fromEntries(off.map((feature) => [feature, false]));
  const switches = Object.fromEntries(untickedServers.map((name): [ServerSwitch, false] => [`mcp_servers.${name}.enabled`, false]));
  const config: CodexSessionConfig = { features, agents: { enabled: false }, memories: { generate_memories: false, use_memories: false }, ...switches };
  return profile.fetch === "deny" ? { ...config, web_search: "disabled" } : config;
}

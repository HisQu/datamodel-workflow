import { claudeAdapter, codexAdapter } from "../../config/agentCatalogue.js";
import type { AgentConfiguration, PermissionProfileConfiguration } from "../../config/generated/connectorConfiguration.js";

/**
 * Whether the agent's harness confines the commands it runs to the Run's box with an OS
 * sandbox the connector turns on (threads.md T-3c): the agent's `command_sandbox`, else the
 * facts checked on 1 Dec 2026 for the pinned Claude Code 2.1.300 and Codex 0.160.1, and for
 * Codex 0.177.4 on 14 Dec (threads.md T-3c). Both
 * sandbox commands on Linux (Bubblewrap) and macOS (Seatbelt); on Windows, Claude Code has
 * none and Codex only with a backend the PC owner configured, so neither counts.
 */
export function commandsSandboxed(agent: AgentConfiguration, platform: NodeJS.Platform = process.platform): boolean {
  if (agent.command_sandbox !== undefined) return agent.command_sandbox === "harness";
  return (agent.adapter === claudeAdapter || agent.adapter === codexAdapter) && (platform === "linux" || platform === "darwin");
}

/** Whether the session may run programs: the profile's `execute`, with `sandboxed` only where the harness confines them. */
export function commandsAllowed(profile: PermissionProfileConfiguration, sandboxed: boolean): boolean {
  return profile.execute === "allow" || (profile.execute === "sandboxed" && sandboxed);
}

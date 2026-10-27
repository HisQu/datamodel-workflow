import type { AgentConfiguration } from "./generated/connectorConfiguration.js";

export const claudeAdapter = "@agentclientprotocol/claude-agent-acp";
export const codexAdapter = "@agentclientprotocol/codex-acp";

/** A built-in agent as `connector.toml` would write it, before the schema's defaults. */
type BuiltInAgent = Pick<AgentConfiguration, "adapter" | "command" | "profile" | "profile_environment_variable" | "env" | "install_hint" | "login_hint">;

/**
 * The agents DMW knows and starts without any configuration (F49): each is on unless the
 * PC owner turns it off (`[agents.<id>] enabled = false`). All use the dedicated profile, so
 * none runs a DMW turn on the person's own login until they sign it in for DMW. What an agent
 * can do, its models and whether it is signed in come from the agent at run time (CN-4).
 *
 * - Claude Code and Codex come with the connector, as the pinned ACP adapters' own programs.
 * - OpenCode is the user's install, through its own ACP mode (`opencode acp`). Its login and
 *   sessions live under XDG_DATA_HOME, which the dedicated profile points at DMW's folder;
 *   the switches keep its Claude Code compatibility, external skills, project configuration
 *   and self-update out of DMW turns. Its global configuration still loads (open point).
 */
export const builtInAgents: Readonly<Record<string, BuiltInAgent>> = {
  "claude-code": { adapter: claudeAdapter, profile: "dedicated", profile_environment_variable: "CLAUDE_CONFIG_DIR" },
  codex: { adapter: codexAdapter, profile: "dedicated", profile_environment_variable: "CODEX_HOME" },
  opencode: {
    command: ["opencode", "acp"],
    profile: "dedicated",
    profile_environment_variable: "XDG_DATA_HOME",
    env: {
      OPENCODE_DISABLE_CLAUDE_CODE: "1",
      OPENCODE_DISABLE_EXTERNAL_SKILLS: "1",
      OPENCODE_DISABLE_PROJECT_CONFIG: "1",
      OPENCODE_DISABLE_AUTOUPDATE: "1",
    },
    install_hint: "Install OpenCode from https://opencode.ai/download, then restart the connector.",
    login_hint: "OpenCode runs its free models without an account; sign in with `opencode auth login` for more.",
  },
};

export function isBuiltInAgent(agentId: string): boolean {
  return Object.hasOwn(builtInAgents, agentId);
}

/**
 * The `agents` table with the built-in agents added, before validation. A table that names
 * its own `adapter` or `command` replaces the built-in agent of that name; any other table
 * changes only the keys it sets (such as `profile` or `enabled`).
 */
export function withBuiltInAgents(configured: unknown): Record<string, unknown> {
  const own = configured !== null && typeof configured === "object" && !Array.isArray(configured) ? (configured as Record<string, unknown>) : {};
  const agents: Record<string, unknown> = {};
  for (const [agentId, builtIn] of Object.entries(builtInAgents)) agents[agentId] = { ...builtIn };
  for (const [agentId, table] of Object.entries(own)) {
    const builtIn = builtInAgents[agentId];
    const replaces = builtIn === undefined || table === null || typeof table !== "object" || "adapter" in table || "command" in table;
    agents[agentId] = replaces ? table : { ...builtIn, ...(table as Record<string, unknown>) };
  }
  return agents;
}

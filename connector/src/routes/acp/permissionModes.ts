import { claudeAdapter, codexAdapter } from "../../config/agentCatalogue.js";
import type { AgentConfiguration } from "../../config/generated/connectorConfiguration.js";
import type { PermissionModeKind } from "../../protocol/messages.js";

/**
 * The mode of each kind (connector.md TA-3) in each carried adapter. A Run chooses a kind
 * (`turn.start` `permission_mode`, Johannes 2 Dec 17:22: "run picks that ceiling but auto is
 * standard"); the turn runs in the agent's mode of that kind. The kinds are the adapters' own
 * (`standard`, `auto_review`, `full_access`), and for `standard` the mode that asks most:
 * Claude Code Manual and Codex Read-only. The modes themselves, their names and the one a
 * session is in come from the agent; a mode the agent no longer offers under that value is
 * simply not offered, and a Run that chose it is refused.
 *
 * An accepted exception to discovering provider facts (28 Oct), until the pull requests to
 * claude-agent-acp and codex-acp land that have each mode report its kind to every client (both
 * report it to one client today): then read that kind from the session and remove this table.
 */
const modesByKind: Readonly<Record<string, PermissionModesByKind>> = {
  [claudeAdapter]: { standard: "default", auto_review: "auto", full_access: "bypassPermissions" },
  [codexAdapter]: { standard: "read-only", auto_review: "agent", full_access: "agent-full-access" },
};

/** The agent's mode of each kind; `null` for any agent DMW doesn't carry an adapter for. */
export function permissionModesOf(agent: Pick<AgentConfiguration, "adapter" | "command">): PermissionModesByKind | null {
  return agent.command === undefined && agent.adapter !== undefined ? (modesByKind[agent.adapter] ?? null) : null;
}

export type PermissionModesByKind = Readonly<Record<PermissionModeKind, string>>;

/** What a turn does with the agent's modes for the Run's kind: select one, keep the agent's own, or refuse the turn. */
export type PermissionModeChoice = { readonly select: string } | { readonly keep: true } | { readonly refuse: true };

/**
 * The turn's mode for the Run's `kind` (TA-3), given the agent's modes by kind and the mode values its session offers.
 * An agent DMW carries no adapter for keeps its own mode for "auto_review" and runs no other; a mode the session
 * doesn't offer, as the user's own settings may withhold one, refuses the turn rather than run in another (M-8).
 */
export function permissionModeChoice(kind: PermissionModeKind, modes: PermissionModesByKind | null, offered: readonly string[]): PermissionModeChoice {
  if (modes === null) return kind === "auto_review" ? { keep: true } : { refuse: true };
  return offered.includes(modes[kind]) ? { select: modes[kind] } : { refuse: true };
}

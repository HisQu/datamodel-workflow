import type { SessionConfigOption } from "@agentclientprotocol/sdk";

import type { AgentReport } from "../protocol/messages.js";

/**
 * Facts a running turn learns about an agent that belong in the next capability report
 * (CN-4, capabilities.md CAP-2): what its latest session offered (models, a reasoning
 * choice), that it needs a login, the version it runs, and the context window a finished
 * turn reported.
 */
export interface AgentObservations {
  observeSession(agentId: string, configOptions: readonly SessionConfigOption[]): void;
  observeStatus(agentId: string, status: Exclude<AgentReport["status"], "ready">, detail: string): void;
  /** The `agentInfo` version a turn's `initialize` gave: a new one means the agent was updated. */
  observeAgentVersion(agentId: string, version: string | null): void;
  /** ACP `usage_update.size` of a completed turn, for each model ID the turn ran as (`null`: the default model). */
  observeContextWindow(agentId: string, modelIds: readonly (string | null)[], tokens: number): void;
}

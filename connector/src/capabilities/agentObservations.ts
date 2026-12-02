import type { SessionConfigOption } from "@agentclientprotocol/sdk";

import type { AgentProgramCheck } from "../agentPrograms/agentPrograms.js";
import type { ContextWindowObservation } from "../routes/acp/contextWindows.js";
import type { LoginCheck } from "./agentAccounts.js";

export type { LoginCheck } from "./agentAccounts.js";

/**
 * Facts a running turn learns about an agent that belong in the next capability report
 * (CN-4, capabilities.md CAP-2): what its latest session offered (models, a reasoning
 * choice), that it needs a login, the version it runs, and the context window a finished
 * turn reported.
 */
export interface AgentObservations {
  observeSession(agentId: string, configOptions: readonly SessionConfigOption[]): void;
  /** A check of the agent's login, begun before the request whose answer shows it (connector.md, agent account state). */
  beginLoginCheck(agentId: string): LoginCheck;
  observeStatus(agentId: string, status: "not_installed" | "failed", detail: string): void;
  /** The `agentInfo` version a turn's `initialize` gave: a new one means the agent was updated. */
  observeAgentVersion(agentId: string, version: string | null): void;
  /** The window a completed turn stated (ACP `usage_update.size`), for the model it ran, identified by its ID. */
  observeContextWindow(agentId: string, modelId: string, observation: ContextWindowObservation): void;
  /** The agent's program as discovery last found it, for a turn that names it (#203); `null` when none is known. */
  discoveredProgram(agentId: string): AgentProgramCheck | null;
}

export const silentAgentObservations: AgentObservations = {
  observeSession: () => undefined,
  beginLoginCheck: () => ({ observe: () => undefined }),
  observeStatus: () => undefined,
  observeAgentVersion: () => undefined,
  observeContextWindow: () => undefined,
  discoveredProgram: () => null,
};

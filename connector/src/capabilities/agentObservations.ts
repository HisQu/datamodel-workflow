import type { SessionConfigOption } from "@agentclientprotocol/sdk";

import type { AgentProgramCheck } from "../agentPrograms/agentPrograms.js";
import type { AgentReport } from "../protocol/messages.js";
import type { ContextWindowObservation } from "../routes/acp/contextWindows.js";

/**
 * Facts a running turn learns about an agent that belong in the next capability report
 * (CN-4, capabilities.md CAP-2): what its latest session offered (models, a reasoning
 * choice), that it needs a login, the version it runs, and the context window a finished
 * turn reported.
 */
export interface AgentObservations {
  observeSession(agentId: string, configOptions: readonly SessionConfigOption[]): void;
  /** A new reading of the observation clock; a turn takes it before the request whose answer it reports. */
  observationMark(): number;
  /** A session opened: the agent was signed in when it answered the request sent at `startedAt`. */
  observeSignedIn(agentId: string, startedAt: number): void;
  /** What an answer to the request sent at `startedAt` showed: a login request, or a missing program. */
  observeStatus(agentId: string, status: Exclude<AgentReport["status"], "ready">, detail: string, startedAt: number): void;
  /** The `agentInfo` version a turn's `initialize` gave: a new one means the agent was updated. */
  observeAgentVersion(agentId: string, version: string | null): void;
  /** The window a completed turn stated (ACP `usage_update.size`), for the model it ran, identified by its ID. */
  observeContextWindow(agentId: string, modelId: string, observation: ContextWindowObservation): void;
  /** The agent's program as discovery last found it, for a turn that names it (#203); `null` when none is known. */
  discoveredProgram(agentId: string): AgentProgramCheck | null;
}

export const silentAgentObservations: AgentObservations = {
  observeSession: () => undefined,
  observationMark: () => 0,
  observeSignedIn: () => undefined,
  observeStatus: () => undefined,
  observeAgentVersion: () => undefined,
  observeContextWindow: () => undefined,
  discoveredProgram: () => null,
};

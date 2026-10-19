import type { SessionConfigOption } from "@agentclientprotocol/sdk";

import type { AgentReport } from "../protocol/messages.js";

/**
 * Facts a running turn learns about an agent that belong in the next capability report
 * (CN-4, capabilities.md CAP-2): what its latest session offered (models, a reasoning
 * choice), or that it needs a login.
 */
export interface AgentObservations {
  observeSession(agentId: string, configOptions: readonly SessionConfigOption[]): void;
  observeStatus(agentId: string, status: Exclude<AgentReport["status"], "ready">, detail: string): void;
}

import type { AgentReport, OfferedModel } from "../protocol/messages.js";

/**
 * Facts a running turn learns about an agent that belong in the next capability report
 * (CN-4): the models its latest session offered, or that it needs a login.
 */
export interface AgentObservations {
  observeModels(agentId: string, models: readonly OfferedModel[]): void;
  observeStatus(agentId: string, status: Exclude<AgentReport["status"], "ready">, detail: string): void;
}

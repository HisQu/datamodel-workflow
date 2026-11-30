import type { AgentProgramCheck } from "../agentPrograms/agentPrograms.js";
import type { AgentReport, CapabilityFact, OfferedModel } from "../protocol/messages.js";
import type { PermissionMode } from "../routes/acp/acpSessionOpener.js";
import type { AgentProbeResult } from "./agentProbe.js";
import type { ModelCatalogueRead } from "./catalogues/modelCatalogue.js";

/** What the capability reporter knows of one agent, from its probe, its program and its sessions. */
export interface AgentState {
  probe: AgentProbeResult | null;
  /** The person's own install of the agent program (O-3); `null` for an agent without a known program. */
  program: AgentProgramCheck | null;
  /** What `programFingerprint` gave when the agent was last discovered; a change means discovering it again. */
  fingerprint: string | null;
  /** A status learned later than the probe, such as a login request (CN-4). */
  observedStatus: { readonly status: Exclude<AgentReport["status"], "ready">; readonly detail: string } | null;
  /** When the observation that found its status started, on the reporter's observation clock. */
  statusFrom: number;
  models: readonly OfferedModel[];
  modelsObservedAt: string | null;
  defaultModelId: string | null;
  reasoningEfforts: NonNullable<AgentReport["reasoning_efforts"]>;
  /** The permission modes its latest session offered (TA-3), for the PC's own page. */
  permissionModes: readonly PermissionMode[];
  sessionFacts: readonly CapabilityFact[];
  /** The agent's own model catalogue as last read, at discovery and on refresh. */
  catalogue: ModelCatalogueRead;
}

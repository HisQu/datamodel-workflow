import type { ProblemPayload } from "../../../api/threads/liveMessages";

/** Why the host's agent can't run on its PC now, where the fix is on that PC (connector.md CP-11, CN-8). */
export interface RouteNotReadyProblem {
  readonly reason: RouteNotReadyReason;
  readonly agentId: string;
  /** The connector of the PC it happened on, which may no longer host the Thread. */
  readonly connectorId: string;
}

const REASONS = ["not_logged_in", "not_installed", "permission_mode_unavailable"] as const;
type RouteNotReadyReason = (typeof REASONS)[number];

/**
 * The agent that isn't ready on a PC, and why, from a recorded problem; else `null`. Module C records it before a turn
 * (CW-1: `capability_mismatch`, naming the PC); the connector, when a turn finds it (`agent_unavailable`, its reason
 * and agent), on the PC of `turnConnectorId`, the turn's own. A record that names no agent keeps its generic words.
 */
export function routeNotReadyOf(problem: ProblemPayload["problem"], turnConnectorId: string | null = null): RouteNotReadyProblem | null {
  const { details } = problem;
  const agentId: unknown = details["agent_id"];
  if (typeof agentId !== "string") return null;
  if (problem.code === "capability_mismatch") {
    const missing: unknown = details["missing"];
    const reason: unknown = Array.isArray(missing) ? (missing as unknown[])[0] : undefined;
    const connectorId: unknown = details["connector_id"];
    return (reason === "not_logged_in" || reason === "not_installed") && typeof connectorId === "string" ? { reason, agentId, connectorId } : null;
  }
  const reason: unknown = details["reason"];
  return problem.code === "agent_unavailable" && turnConnectorId !== null && isReason(reason) ? { reason, agentId, connectorId: turnConnectorId } : null;
}

function isReason(value: unknown): value is RouteNotReadyReason {
  return (REASONS as readonly unknown[]).includes(value);
}

import { PROBLEM_CAUSE_VALUES, type UsageLimit } from "../../../api/generated/problemCodes";
import type { ProblemPayload } from "../../../api/threads/liveMessages";
import { causeOf } from "../../../errors/problemCauses";

/** Why the host's agent can't run on its PC now, where the fix is on that PC (connector.md CP-11, CN-8, CN-5 step 8). */
export interface RouteNotReadyProblem {
  readonly reason: RouteNotReadyReason;
  readonly agentId: string;
  /** The connector of the PC it happened on, which may no longer host the Thread. */
  readonly connectorId: string;
  /**
   * For `permission_mode_unavailable`: whether the PC refused the Run's own choice, which the Run changes, rather than
   * the mode a 0.1.14 or 0.1.15 connector's owner chose for the agent there, which its owner changes on its page.
   */
  readonly runsChoice?: boolean;
  /** For `usage_limit`: which limit the LLM account behind the agent reached, and when it resets, if the agent said. */
  readonly usageLimit?: { readonly limit: UsageLimit; readonly resetsAt: string | null };
}

const REASONS = ["not_logged_in", "not_installed", "permission_mode_unavailable", "usage_limit"] as const;
type RouteNotReadyReason = (typeof REASONS)[number];

/**
 * The agent that isn't ready on a PC, and why, from a recorded problem; else `null`. Module C records it before a turn
 * (CW-1: `capability_mismatch`, naming the PC); the connector, when a turn finds it (`agent_unavailable`, its reason
 * and agent), on the PC of `turnConnectorId`, the turn's own; and a turn stopped by its LLM account's limit
 * (`agent_failed`, reason `usage_limit`), which another account signed in there lifts. A record that names no agent keeps
 * its generic words.
 */
export function routeNotReadyOf(
  problem: ProblemPayload["problem"],
  turnConnectorId: string | null = null,
): RouteNotReadyProblem | null {
  const { details } = problem;
  const agentId: unknown = details["agent_id"];
  if (typeof agentId !== "string") return null;
  if (problem.code === "capability_mismatch") {
    const missing: unknown = details["missing"];
    const reason: unknown = Array.isArray(missing) ? (missing as unknown[])[0] : undefined;
    const connectorId: unknown = details["connector_id"];
    return (reason === "not_logged_in" || reason === "not_installed") && typeof connectorId === "string"
      ? { reason, agentId, connectorId }
      : null;
  }
  const reason: unknown = details["reason"];
  if (turnConnectorId === null) return null;
  const failed = causeOf(problem, "agent_failed");
  if (failed?.reason === "usage_limit") {
    // A record stored before the server checked causes may name a limit or reset the registry doesn't: the general words.
    const limit = PROBLEM_CAUSE_VALUES.UsageLimit.find((known) => known === failed.limit) ?? "usage";
    const resetsAt = typeof failed.resets_at === "string" ? failed.resets_at : null;
    return { reason: failed.reason, agentId, connectorId: turnConnectorId, usageLimit: { limit, resetsAt } };
  }
  if (problem.code !== "agent_unavailable" || !isReason(reason) || reason === "usage_limit") return null;
  const runsChoice =
    reason === "permission_mode_unavailable" ? { runsChoice: typeof details["permission_mode"] === "string" } : {};
  return { reason, agentId, connectorId: turnConnectorId, ...runsChoice };
}

function isReason(value: unknown): value is RouteNotReadyReason {
  return (REASONS as readonly unknown[]).includes(value);
}

import { AgentProfileError } from "../adapterLaunch.js";
import { resolveAgentTarget } from "../agentTarget.js";
import type { AccountStatusAnswer, AccountStatusRequest } from "./accountStatus.js";
import { readAuthStatus } from "./nativeAccount.js";

const longestDeadlineMilliseconds = 60_000;

/**
 * Whether the agent is signed in in a setup, as its own status says (`ReadAccountStatus`): its
 * adapter started from that setup's target, its first login report within the deadline, the
 * adapter ended. It changes no login and takes no lock: a read never waits for an operation.
 */
export async function readAccountStatus(request: AccountStatusRequest): Promise<AccountStatusAnswer> {
  let resolved: ReturnType<typeof resolveAgentTarget>;
  try {
    resolved = resolveAgentTarget(request.agentId, request.agent, request.setup, request.dataDirectory);
  } catch (error) {
    if (error instanceof AgentProfileError) return { kind: "unknown", reason: "unsupported" };
    throw error;
  }
  if (resolved.kind === "not_installed") return { kind: "unknown", reason: "not_installed" };
  const status = await readAuthStatus(resolved.target, {
    connectorVersion: request.connectorVersion,
    initializeTimeoutMilliseconds: request.initializeTimeoutMilliseconds,
    signal: AbortSignal.timeout(Math.min(request.deadlineMilliseconds, longestDeadlineMilliseconds)),
  });
  if (status.kind === "not_started") return { kind: "unknown", reason: "agent_failed" };
  if (status.kind === "not_reported") return { kind: "unknown", reason: "no_report" };
  return status.report;
}

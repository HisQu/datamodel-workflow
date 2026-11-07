import { AgentProfileError } from "../adapterLaunch.js";
import { resolveAgentTarget, type AgentTarget } from "../agentTarget.js";
import { AccountScopeFolderError, beginScopeChange } from "./accountScopes.js";
import type { AccountStatusAnswer, AccountStatusRequest } from "./accountStatus.js";
import { readAuthStatus } from "./nativeAccount.js";

const longestDeadlineMilliseconds = 60_000;

/**
 * Whether the agent is signed in in a setup, as its own status says (`ReadAccountStatus`): its
 * adapter started from that setup's target, its first login report within the deadline or until
 * its caller aborts, the adapter ended. It changes no login, and takes the login's lock only when
 * asked (`holdLogin`), releasing it however the read ends.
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
  if (request.holdLogin !== true) return await read(resolved.target, request);
  let scope: ReturnType<typeof beginScopeChange>;
  try {
    scope = beginScopeChange(request.dataDirectory, resolved.target.scopeKey);
  } catch (error) {
    // A login whose folder can't be used safely can't be held either.
    if (!(error instanceof AccountScopeFolderError)) throw error;
    return { kind: "unknown", reason: "busy" };
  }
  if (scope.kind === "busy") return { kind: "unknown", reason: "busy" };
  try {
    return await read(resolved.target, request);
  } finally {
    // A read changes no login: the generation stays.
    scope.change.release();
  }
}

async function read(target: AgentTarget, request: AccountStatusRequest): Promise<AccountStatusAnswer> {
  const deadline = AbortSignal.timeout(Math.min(request.deadlineMilliseconds, longestDeadlineMilliseconds));
  const status = await readAuthStatus(target, {
    connectorVersion: request.connectorVersion,
    initializeTimeoutMilliseconds: request.initializeTimeoutMilliseconds,
    signal: request.signal === undefined ? deadline : AbortSignal.any([deadline, request.signal]),
  });
  if (status.kind === "not_started") return { kind: "unknown", reason: "agent_failed" };
  if (status.kind === "not_reported") return { kind: "unknown", reason: "no_report" };
  return status.report;
}

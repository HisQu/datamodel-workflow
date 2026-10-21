import { redactText } from "../../logging/redaction.js";
import type { ProblemDetails } from "../../protocol/problems.js";
import { isAuthenticationRequired } from "./acpSessionOpener.js";

/** Why an agent's prompt failed, in words a Thread can show (F-2, NFR-5). */
export type AgentFailureReason = "not_logged_in" | "usage_limit" | "model_unavailable" | "context_too_long" | "network" | "exited" | "error";

export interface AgentFailure {
  readonly reason: AgentFailureReason;
  readonly detail: string;
  readonly details: ProblemDetails;
  /** The agent's JSON-RPC error code, for the log (CN-13 allows error codes). */
  readonly agentErrorCode: number | null;
}

const reasonDetails: Readonly<Record<AgentFailureReason, string>> = {
  not_logged_in: "The agent is not logged in on the host's PC. Its owner logs in with `dmw-connector agents login <agent>` (dedicated profile) or the agent's own login, then runs the step again.",
  usage_limit: "The agent's provider refused the turn: a usage or rate limit is reached. Try again later or choose another agent.",
  model_unavailable: "The agent's provider does not offer the chosen model to this login. Choose another model.",
  context_too_long: "The agent's provider refused the turn: the conversation is longer than the model's context.",
  network: "The agent could not reach its provider. Check the host PC's network, then run the step again.",
  exited: "The agent's program exited during the turn.",
  error: "The agent returned an error.",
};

/** Message patterns, checked in order; the first that matches names the reason. */
const reasonPatterns: readonly (readonly [AgentFailureReason, RegExp])[] = [
  ["not_logged_in", /auth(entication|orization)? required|not logged in|unauthori[sz]ed|\b401\b|log ?in again|invalid api key|token (has )?expired/i],
  ["usage_limit", /usage limit|rate limit|quota|too many requests|\b429\b|insufficient credit/i],
  ["context_too_long", /context (length|window)|too many tokens|prompt is too long|maximum context/i],
  ["model_unavailable", /model\b.*\b(not found|not supported|does not exist|unavailable|not available)|unknown model|invalid model/i],
  ["network", /ENOTFOUND|ECONNREFUSED|ECONNRESET|ETIMEDOUT|network|stream disconnected|connection (error|refused|reset)/i],
];

/** Removes what a Thread must not show: keys and tokens (redaction), local paths, line breaks. */
export function sanitizedAgentMessage(message: string): string {
  const withoutPaths = message
    .replace(/[A-Za-z]:\\[^\s"'`]*/g, "[path]")
    .replace(/(?<![\w.])\/(?:home|Users|tmp|var|private|root|mnt|opt)\/[^\s"'`]*/g, "[path]");
  const oneLine = redactText(withoutPaths).replace(/\s+/g, " ").trim();
  return oneLine.length > 200 ? `${oneLine.slice(0, 199)}…` : oneLine;
}

/**
 * Names the reason a prompt failed, from the agent's JSON-RPC error and whether its process
 * still runs. An error without a JSON-RPC code is the connection closing: the adapter
 * exited, often before Node reports it. The agent's own message goes into `details`,
 * sanitized, so an unknown failure still says what the agent reported; it never carries a
 * key, a token or a local path.
 */
export function describeAgentFailure(error: unknown, adapterExited: boolean): AgentFailure {
  const { code, message } = errorParts(error);
  const reason: AgentFailureReason = isAuthenticationRequired(error)
    ? "not_logged_in"
    : (reasonPatterns.find(([, pattern]) => pattern.test(message))?.[0] ?? (adapterExited || code === null ? "exited" : "error"));
  // Without a code the words are the connection's own ("ACP connection closed"), not the agent's.
  const reported = code === null ? "" : sanitizedAgentMessage(message);
  const details: ProblemDetails = {
    reason,
    ...(code === null ? {} : { agent_error_code: code }),
    ...(reported === "" ? {} : { agent_message: reported }),
  };
  const detail = reported === "" ? reasonDetails[reason] : `${reasonDetails[reason]} The agent said: "${reported}"`;
  return { reason, detail, details, agentErrorCode: code };
}

/** The JSON-RPC error's code, and its message with the adapter's `data.details` if any. */
function errorParts(error: unknown): { readonly code: number | null; readonly message: string } {
  if (error === null || typeof error !== "object") return { code: null, message: typeof error === "string" ? error : "" };
  const { code, message, data } = error as { code?: unknown; message?: unknown; data?: unknown };
  const reportedData = data as { details?: unknown; message?: unknown } | null | undefined;
  const dataDetails = typeof data === "string" ? data : (reportedData?.details ?? reportedData?.message);
  const parts = [message, dataDetails].filter((part): part is string => typeof part === "string" && part !== "");
  return { code: typeof code === "number" ? code : null, message: parts.join(": ") };
}

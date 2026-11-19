import { GtaUnavailableError } from "../../gta/gtaSidecar.js";
import { JsonRpcError } from "../../gta/jsonRpcConnection.js";
import type { Problem } from "../../protocol/messages.js";
import { createProblem, type ConnectorProblemCode } from "../../protocol/problems.js";
import type { TurnExecution } from "../turnRoute.js";

export class TurnStoppedError extends Error {}

/** The route's key is not in the keychain. */
export class MissingKeyError extends Error {}

/** A problem before it names the message it is about. */
export interface ProblemParts {
  readonly code: ConnectorProblemCode;
  readonly detail: string;
  readonly details: Readonly<Record<string, string | number | null>>;
}

/**
 * The `gta_code`s GTA sends (its `completion/errors.py`, `provider_errors.py`, `serve/`). GTA's contract types
 * the field as a string, so the connector relays only these. The list belongs in GTA's contract as an enum.
 */
const publishedGtaCodes: ReadonlySet<string> = new Set([
  "authentication", "invalid_request", "invalid_params", "context_too_long", "deadline_exceeded", "unavailable", "provider_cleanup",
  "output_limit", "insufficient_credits", "rate_limited", "provider_error", "provider_timeout", "unknown_route", "mcp_unavailable",
  "reserved_method", "unknown_method", "not_initialized", "cancelled", "internal", "contract_version_mismatch", "discovery_unavailable",
]);

/** Problems that still show the provider accepted the key: a limit, not a refusal. */
const keyAcceptingCodes: ReadonlySet<string> = new Set<ConnectorProblemCode>(["provider_insufficient_credits", "provider_rate_limited"]);

export function keyAccepted(code: string): boolean {
  return keyAcceptingCodes.has(code);
}

/**
 * A failure of a GTA call as a problem (CN-6), the one mapping for turns, the capability
 * report and the commands: GTA's stable `gta_code` and its non-secret facts (a wait, a
 * measured window), never a provider's message or a key.
 */
export function gtaProblemOf(error: unknown): ProblemParts {
  if (error instanceof MissingKeyError) {
    // No registry code fits a missing key yet (Q-56).
    return { code: "agent_unavailable", detail: "The API key of this route is not in the keychain.", details: {} };
  }
  if (error instanceof GtaUnavailableError) return { code: "agent_unavailable", detail: error.message, details: {} };
  if (!(error instanceof JsonRpcError)) return { code: "provider_request_failed", detail: "The request failed on the connector.", details: { provider_status: null } };
  const data = error.data;
  const wait = { retry_after_seconds: data?.retry_after_seconds ?? null };
  switch (error.gtaCode) {
    case "authentication":
      return { code: "provider_authentication_failed", detail: "The provider refused the key.", details: {} };
    case "insufficient_credits":
      return { code: "provider_insufficient_credits", detail: "The provider reports that the route's credit or quota is used up.", details: wait };
    case "rate_limited":
      return { code: "provider_rate_limited", detail: "The provider still limited requests after GTA's retries.", details: wait };
    case "context_too_long":
      return {
        code: "context_limit_exceeded",
        detail: "The conversation no longer fits the model's context window.",
        details: { context_window_tokens: data?.context_window_tokens ?? null, prompt_tokens: data?.prompt_tokens ?? null },
      };
    default:
      return {
        code: "provider_request_failed",
        detail: error.gtaCode === "invalid_params" || error.gtaCode === "invalid_request" ? "GTA refused the request." : "The provider refused or failed the request.",
        // A code GTA publishes is a reason code; any other value is GTA's own text and stays off the Run (D-4).
        details: { gta_code: error.gtaCode !== null && publishedGtaCodes.has(error.gtaCode) ? error.gtaCode : null, provider_status: null },
      };
  }
}

export function problemOfApiFailure(error: unknown, execution: TurnExecution): Problem {
  const { code, detail, details } = gtaProblemOf(error);
  return createProblem(code, detail, execution.startMessageId, { ...details });
}

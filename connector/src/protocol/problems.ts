import { problemCodeSpecifications } from "./generated/problemSpecifications.js";
import type { Problem, ProblemCode } from "./messages.js";

/** The typed causes the server's registry gives some codes' details (kernel/problem_causes.py). */
export type { AgentFailedCause, AgentFailureReason, SessionOpenStage, UsageLimit } from "./generated/problemSpecifications.js";

/** The codes this connector raises (connector-protocol.md "Errors"). */
export type ConnectorProblemCode = Extract<
  ProblemCode,
  | "internal_error"
  | "configuration_invalid"
  | "protocol_message_invalid"
  | "message_type_unsupported"
  | "connector_busy"
  | "agent_unavailable"
  | "model_unavailable"
  | "permission_profile_unknown"
  | "skill_server_unavailable"
  | "agent_session_unavailable"
  | "turn_input_digest_mismatch"
  | "agent_failed"
  | "turn_interrupted"
  | "turn_timed_out"
  | "permission_answer_impossible"
  | "provider_authentication_failed"
  | "provider_rate_limited"
  | "provider_insufficient_credits"
  | "provider_request_failed"
  | "context_limit_exceeded"
  | "item_tools_denied"
  | "tool_consent_required"
  | "workspace_access_denied"
  | "tool_runtime_unavailable"
  | "tool_environment_failed"
  | "tool_model_unavailable"
  | "tool_input_unavailable"
  | "tool_timed_out"
  | "tool_failed"
  | "tool_output_too_large"
  | "tool_output_upload_failed"
>;

export type ProblemDetails = Readonly<Record<string, string | number | boolean | null | readonly string[]>>;

/**
 * A problem about one message (`request_id` is that message's ID). `detail` and `details`
 * must never carry keys, tokens, prompts, outputs or local paths.
 */
export function createProblem(
  code: ConnectorProblemCode,
  detail: string,
  aboutMessageId: string,
  details: ProblemDetails = {},
): Problem {
  const specification = problemCodeSpecifications[code];
  return {
    type: `urn:dmw:error:${code}`,
    title: specification.title,
    status: specification.status,
    detail,
    instance: `urn:dmw:connector-message:${aboutMessageId}`,
    code,
    request_id: aboutMessageId,
    details: { ...details },
  };
}

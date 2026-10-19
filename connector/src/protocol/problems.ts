import type { Problem, ProblemCode } from "./messages.js";

/** The codes this connector raises (connector-protocol.md "Errors"). */
export type ConnectorProblemCode = Extract<
  ProblemCode,
  | "internal_error"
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
  | "workspace_access_denied"
  | "tool_runtime_unavailable"
  | "tool_environment_failed"
  | "tool_input_unavailable"
  | "tool_timed_out"
  | "tool_failed"
  | "tool_output_too_large"
  | "tool_output_upload_failed"
>;

interface ProblemCodeSpecification {
  readonly status: number;
  readonly title: string;
}

/**
 * Status and title per code, as in the server's one registry (`kernel/errors.py`), so a
 * problem means the same on every surface. The exported schema carries only the code
 * enum; Q-51 asks to export statuses and titles too, so this table can go.
 */
const problemCodeSpecifications: Readonly<Record<ConnectorProblemCode, ProblemCodeSpecification>> = {
  internal_error: { status: 500, title: "Internal error" },
  protocol_message_invalid: { status: 400, title: "Invalid protocol message" },
  message_type_unsupported: { status: 400, title: "Message type unsupported" },
  connector_busy: { status: 503, title: "Connector busy" },
  agent_unavailable: { status: 503, title: "Agent unavailable" },
  model_unavailable: { status: 422, title: "Model unavailable" },
  permission_profile_unknown: { status: 422, title: "Unknown permission profile" },
  skill_server_unavailable: { status: 503, title: "Skill server unavailable" },
  agent_session_unavailable: { status: 409, title: "Agent session unavailable" },
  turn_input_digest_mismatch: { status: 400, title: "Turn input digest mismatch" },
  agent_failed: { status: 502, title: "Agent failed" },
  turn_interrupted: { status: 503, title: "Turn interrupted" },
  turn_timed_out: { status: 504, title: "Turn timed out" },
  permission_answer_impossible: { status: 502, title: "Permission answer impossible" },
  provider_authentication_failed: { status: 502, title: "Provider authentication failed" },
  provider_rate_limited: { status: 429, title: "Provider rate limited" },
  provider_insufficient_credits: { status: 402, title: "Provider credit exhausted" },
  provider_request_failed: { status: 502, title: "Provider request failed" },
  context_limit_exceeded: { status: 422, title: "Context limit exceeded" },
  item_tools_denied: { status: 403, title: "Item tools denied" },
  workspace_access_denied: { status: 403, title: "Workspace access denied" },
  tool_environment_failed: { status: 502, title: "Tool environment failed" },
  tool_input_unavailable: { status: 422, title: "Tool input unavailable" },
  tool_output_upload_failed: { status: 502, title: "Tool output upload failed" },
  tool_runtime_unavailable: { status: 422, title: "Tool runtime unavailable" },
  tool_timed_out: { status: 504, title: "Tool timed out" },
  tool_failed: { status: 502, title: "Tool failed" },
  tool_output_too_large: { status: 422, title: "Tool output too large" },
};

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

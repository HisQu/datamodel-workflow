import type { PendingToolApproval, ThreadEntry } from "../../../api/threads/liveMessages";
import type { ToolApprovalOutcome } from "../../../api/threads/toolApprovalsApi";

/**
 * A tool version runs on a PC only after its owner approves it (security review H-1,
 * connector.md "Consent to each tool version"). The connector refuses the turn with this
 * code, and the server keeps the turn waiting until it is approved (TR-B1-01); the current
 * step then says what to approve and where (web-app.md WA-3). The host may answer it in the
 * Thread, wherever they are signed in; the server relays the answer to that PC's connector,
 * which decides (TA-6). Pure.
 */
export const TOOL_CONSENT_REQUIRED = "tool_consent_required";

/** The request an open turn waits on, as its PC's connector holds it: the host may answer it here (TA-6). */
export interface AnswerableRequest {
  readonly threadId: string;
  readonly turnId: string;
  readonly pending: PendingToolApproval;
}

export interface ToolApproval {
  readonly toolName: string;
  /** The tool version the owner approves: `<item>@<version>`, as the connector lists it. */
  readonly toolReference: string;
  /** In a terminal on the host's PC, naming this server (connector.md, consent to each tool version). */
  readonly connectorCommand: string;
  /** `null` for a run that failed before TR-B1-01, or a connector that reports no request. */
  readonly answerable: AnswerableRequest | null;
}

interface ApprovedTool {
  readonly reference: string;
  readonly name: string;
}

function toolApproval(tool: ApprovedTool, serverOrigin: string, answerable: AnswerableRequest | null): ToolApproval {
  return { toolName: tool.name, toolReference: tool.reference, connectorCommand: `dmw-connector tools approve --server ${serverOrigin}`, answerable };
}

/** What the host's PC must approve before the step can run, for a refusal of this kind (a run that failed before TR-B1-01). */
export function toolApprovalOf(problemCode: string, tool: ApprovedTool, serverOrigin: string): ToolApproval | null {
  return problemCode === TOOL_CONSENT_REQUIRED ? toolApproval(tool, serverOrigin, null) : null;
}

/** The approval the open tool turn `turnId` waits for, from its request in `entries`; `null` while the request isn't held. */
export function awaitedToolApproval(entries: readonly ThreadEntry[], threadId: string, turnId: string, serverOrigin: string, pending: PendingToolApproval | null): ToolApproval | null {
  const request = entries.findLast((entry) => entry.payload.kind === "tool_turn_requested" && entry.payload.turn_id === turnId)?.payload;
  if (request?.kind !== "tool_turn_requested") return null;
  return toolApproval({ reference: request.run.tool, name: request.run.tool_name }, serverOrigin, pending === null ? null : { threadId, turnId, pending });
}

/** Who vouches for the version, as the PC's own page words it: its author, and reviewers other than the author. */
export type ToolVouch =
  | { readonly kind: "reviewed"; readonly author: string | null; readonly reviewers: readonly string[] }
  | { readonly kind: "authorOnly"; readonly author: string }
  | { readonly kind: "unknown" };

export function vouchOf(tool: PendingToolApproval["tool"]): ToolVouch {
  const reviewers = tool.reviewers.filter((reviewer) => reviewer !== tool.author);
  if (reviewers.length > 0) return { kind: "reviewed", author: tool.author, reviewers };
  return tool.author === null ? { kind: "unknown" } : { kind: "authorOnly", author: tool.author };
}

/** The words for what the PC's connector made of the host's answer (`threads.toolApproval.outcomes.*`). */
export function outcomeTextKey(outcome: ToolApprovalOutcome, answer: "approved" | "denied"): string {
  if (outcome === "recorded") return answer === "approved" ? "approved" : "declined";
  const keys: Readonly<Record<Exclude<ToolApprovalOutcome, "recorded">, string>> = {
    not_pending: "notPending",
    expired: "expired",
    off: "off",
    not_owner: "notOwner",
    no_answer: "noAnswer",
    update_needed: "updateNeeded",
  };
  return keys[outcome];
}

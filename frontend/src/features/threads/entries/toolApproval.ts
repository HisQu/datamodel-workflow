import type { ThreadEntry } from "../../../api/threads/liveMessages";

/**
 * A tool version runs on a PC only after its owner approves it there (security review H-1,
 * connector.md "Consent to each tool version"). The connector refuses the turn with this
 * code, and the server keeps the turn waiting until it is approved (TR-B1-01); the current
 * step then says what to approve and how (web-app.md WA-3). Nothing here approves anything:
 * approval stays on that PC, on its approval page or in its terminal. Pure.
 */
export const TOOL_CONSENT_REQUIRED = "tool_consent_required";

export interface ToolApproval {
  readonly toolName: string;
  /** The tool version the owner approves: `<item>@<version>`, as the connector lists it. */
  readonly toolReference: string;
  /** In a terminal on the host's PC, naming this server (connector.md, consent to each tool version). */
  readonly connectorCommand: string;
}

interface ApprovedTool {
  readonly reference: string;
  readonly name: string;
}

function toolApproval(tool: ApprovedTool, serverOrigin: string): ToolApproval {
  return { toolName: tool.name, toolReference: tool.reference, connectorCommand: `dmw-connector tools approve --server ${serverOrigin}` };
}

/** What the host's PC must approve before the step can run, for a refusal of this kind (a run that failed before TR-B1-01). */
export function toolApprovalOf(problemCode: string, tool: ApprovedTool, serverOrigin: string): ToolApproval | null {
  return problemCode === TOOL_CONSENT_REQUIRED ? toolApproval(tool, serverOrigin) : null;
}

/** The approval the open tool turn `turnId` waits for, from its request in `entries`; `null` while the request isn't held. */
export function awaitedToolApproval(entries: readonly ThreadEntry[], turnId: string, serverOrigin: string): ToolApproval | null {
  const request = entries.findLast((entry) => entry.payload.kind === "tool_turn_requested" && entry.payload.turn_id === turnId)?.payload;
  return request?.kind === "tool_turn_requested" ? toolApproval({ reference: request.run.tool, name: request.run.tool_name }, serverOrigin) : null;
}

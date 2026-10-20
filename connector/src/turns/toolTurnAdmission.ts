import type { ConnectorConfiguration } from "../config/loadConfiguration.js";
import { isOnServerOrigin, type ServerOrigin } from "../config/serverOrigin.js";
import { turnInputDigest } from "../protocol/canonicalJson.js";
import type { ToolRuntimeKind, ToolTurnStart } from "../protocol/messages.js";
import type { ToolConsentDecision } from "../tools/consent/toolConsent.js";
import { matchesGitBlobId } from "../tools/gitBlobId.js";
import { workspaceFilesOf } from "./toolTurnSpecification.js";
import type { TurnAdmission } from "./turnAdmission.js";

export interface ToolAdmissionContext {
  readonly configuration: ConnectorConfiguration;
  /** The paired server: the upload URL must be on it. */
  readonly serverOrigin: ServerOrigin;
  readonly runtimeAvailable: (runtime: ToolRuntimeKind) => boolean;
  /** The PC owner's consent to this tool version; asked last, so only a turn that could run asks. */
  readonly consent: (turn: ToolTurnStart) => ToolConsentDecision;
  readonly runningTurnCount: number;
  readonly runningToolRunCount: number;
}

const accept: TurnAdmission = { kind: "accept" };

function reject(code: Extract<TurnAdmission, { kind: "reject" }>["code"], detail: string, retriable = false): TurnAdmission {
  return { kind: "reject", code, detail, retriable };
}

/**
 * The checks before a tool turn is accepted (processes.md P-5, P-6). A rejected turn ran
 * nothing. The frozen input must be exactly what the server pinned: its digest, the tool
 * file's Git blob ID and every input value's digest. The PC owner's profile decides
 * whether reviewed tools run at all (`item_tools`, Q-81), and whether a tool may be given a
 * file from the profile's workspace (`item_tools_workspace`). The owner's consent decides
 * whether this tool version runs here (security review H-1).
 */
export function admitToolTurn(turn: ToolTurnStart, context: ToolAdmissionContext): TurnAdmission {
  const { configuration } = context;
  const request = turn.tool;
  if (turnInputDigest(request) !== turn.input_digest) {
    return reject("turn_input_digest_mismatch", "The tool turn's input does not match its digest.");
  }
  if (!matchesGitBlobId(request.tool.text, request.tool.blob_id)) {
    return reject("turn_input_digest_mismatch", "The tool file does not match its blob ID.");
  }
  if (Object.values(request.inputs).some((input) => input !== undefined && turnInputDigest(input.value) !== input.digest)) {
    return reject("turn_input_digest_mismatch", "A tool input does not match its digest.");
  }

  if (turn.output_upload != null && !isOnServerOrigin(turn.output_upload.url, context.serverOrigin)) {
    return reject("protocol_message_invalid", "The turn's upload URL is not on the paired server's origin.");
  }

  const profile = configuration.permission_profiles[turn.permission_profile];
  if (profile === undefined) return reject("permission_profile_unknown", "No permission profile of that name on this PC.");
  if (profile.item_tools !== "allow") return reject("item_tools_denied", "The PC owner's profile does not let item tools run.");
  if (Object.keys(workspaceFilesOf(turn)).length > 0 && (profile.item_tools_workspace === "none" || profile.workspace === "")) {
    return reject("workspace_access_denied", "The tool reads a file from the workspace, and the PC owner's profile gives tools no workspace.");
  }

  if (turn.route.runtime !== request.runtime || !context.runtimeAvailable(request.runtime)) {
    return reject("tool_runtime_unavailable", "This PC does not offer the tool's runtime.");
  }
  // Model calls go only through the connector's loopback endpoint, which comes with W2-1.
  if (request.model_use !== "none") return reject("tool_runtime_unavailable", "This connector does not run tools that call a model yet.");

  if (context.runningTurnCount >= configuration.limits.maximum_concurrent_turns) {
    return reject("connector_busy", "No free turn slot.", true);
  }
  if (context.runningToolRunCount >= configuration.limits.maximum_concurrent_tool_runs) {
    return reject("connector_busy", "No free tool run slot.", true);
  }
  switch (context.consent(turn)) {
    case "run":
      return accept;
    case "denied":
      return reject("item_tools_denied", "The PC owner declined this tool version on this PC.");
    case "ask":
      return reject(
        "tool_consent_required",
        "This tool version has not run on the host's PC before. Its owner approves it there with `dmw-connector tools approve` (or `just connector-approve-tool`); then run the step again.",
      );
  }
}

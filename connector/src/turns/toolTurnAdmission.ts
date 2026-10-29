import type { ConnectorConfiguration } from "../config/loadConfiguration.js";
import { isOnServerOrigin, type ServerOrigin } from "../config/serverOrigin.js";
import { turnInputDigest } from "../protocol/canonicalJson.js";
import type { PendingToolApproval, ToolModelIdentity, ToolRuntimeKind, ToolTurnStart } from "../protocol/messages.js";
import type { ToolConsentCheck } from "../tools/consent/toolConsent.js";
import { matchesGitBlobId } from "../tools/gitBlobId.js";
import { workspaceFilesOf } from "./toolTurnSpecification.js";
import type { TurnAdmission } from "./turnAdmission.js";

export interface ToolAdmissionContext {
  readonly configuration: ConnectorConfiguration;
  /** The paired server: the upload URL must be on it. */
  readonly serverOrigin: ServerOrigin;
  readonly runtimeAvailable: (runtime: ToolRuntimeKind) => boolean;
  /** Whether the model's exact checkpoint is in this PC's model folder. */
  readonly modelAvailable: (model: ToolModelIdentity) => boolean;
  /** The PC owner's consent to this tool version; asked last, so only a turn that could run asks. */
  readonly consent: (turn: ToolTurnStart) => ToolConsentCheck;
  /** Turn slots held: a tool run in its agent turn's slot holds none of its own. */
  readonly runningTurnCount: number;
  readonly runningToolRunCount: number;
  /** Whether the turn names an agent turn running here (`called_in`), whose slot it takes. */
  readonly inParentSlot: boolean;
}

const accept: TurnAdmission = { kind: "accept" };

function reject(code: Extract<TurnAdmission, { kind: "reject" }>["code"], detail: string, retriable = false, pendingApproval?: PendingToolApproval): TurnAdmission {
  return { kind: "reject", code, detail, retriable, ...(pendingApproval === undefined ? {} : { pendingApproval }) };
}

type ModelUseProblem = { readonly code: "tool_runtime_unavailable" | "protocol_message_invalid"; readonly detail: string };

/**
 * Whether the run's model use is one this connector runs: none, or a local embedding model
 * whose exact checkpoint is in this PC's model folder.
 */
function modelUseProblem(request: ToolTurnStart["tool"], modelAvailable: (model: ToolModelIdentity) => boolean): ModelUseProblem | null {
  const model = request.model ?? null;
  switch (request.model_use) {
    case "none":
      return model === null ? null : { code: "protocol_message_invalid", detail: "A tool that uses no embedding model names one." };
    case "embedding":
      if (model === null) return { code: "protocol_message_invalid", detail: "An embedding tool's run names no model." };
      if (model.location !== "local") {
        return { code: "tool_runtime_unavailable", detail: "This connector runs embedding tools with a local model only; embeddings over an API go through GTA, which is not built yet." };
      }
      if (!modelAvailable(model)) {
        return {
          code: "tool_runtime_unavailable",
          detail: `The embedding model ${model.id}@${model.revision} is not in this PC's model folder. Its owner fetches it once with \`just embedding-model-fetch ${model.id} ${model.revision}\`.`,
        };
      }
      return null;
  }
}

/**
 * The checks before a tool turn is accepted (processes.md P-5, P-6). A rejected turn ran
 * nothing. The frozen input must be exactly what the server pinned: its digest, the tool
 * file's Git blob ID and every input value's digest. The PC owner's profile decides
 * whether reviewed tools run at all (`item_tools`, Q-81), and whether a tool may be given a
 * file from the profile's workspace (`item_tools_workspace`). An embedding tool runs only
 * with a local model whose checkpoint is in the model folder: no route, key or payment
 * (vector-search.md V-4); embeddings over an API wait for GTA (ADR-0020). The owner's
 * consent decides whether this tool version runs here (security review H-1).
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
  if (turn.source_read != null && !isOnServerOrigin(turn.source_read.url, context.serverOrigin)) {
    return reject("protocol_message_invalid", "The turn's source read URL is not on the paired server's origin.");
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
  const modelProblem = modelUseProblem(request, context.modelAvailable);
  if (modelProblem !== null) return reject(modelProblem.code, modelProblem.detail);

  // An agent's `run_tool` run takes its agent turn's slot: agent turns that hold every slot
  // must not starve the runs they wait on. The tool run limit still holds.
  if (!context.inParentSlot && context.runningTurnCount >= configuration.limits.maximum_concurrent_turns) {
    return reject("connector_busy", "No free turn slot.", true);
  }
  if (context.runningToolRunCount >= configuration.limits.maximum_concurrent_tool_runs) {
    return reject("connector_busy", "No free tool run slot.", true);
  }
  const consent = context.consent(turn);
  switch (consent.decision) {
    case "run":
      return accept;
    case "denied":
      return reject("item_tools_denied", "The PC owner declined this tool version on this PC.");
    case "ask":
      // A wait, not a failure (TR-B1-01): the server sends the turn again, and it runs once approved.
      return reject(
        "tool_consent_required",
        `This tool version has not run on the host's PC before. Its owner approves it in the Thread, on the connector's approval page or with \`dmw-connector tools approve --server ${context.serverOrigin}\` (or \`just connector-approve-tool\`); the step runs once it is approved.`,
        true,
        consent.pending,
      );
  }
}

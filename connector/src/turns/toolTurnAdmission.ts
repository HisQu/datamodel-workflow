import type { ConnectorConfiguration } from "../config/loadConfiguration.js";
import { isOnServerOrigin, type ServerOrigin } from "../config/serverOrigin.js";
import { turnInputDigest } from "../protocol/canonicalJson.js";
import type { PendingToolApproval, ToolRun, ToolRunStart, ToolRuntimeKind } from "../protocol/messages.js";
import type { ToolConsentCheck } from "../tools/consent/toolConsent.js";
import { isToolVersionOfItsReference } from "../tools/gitBlobId.js";
import { runFolderNamesProblem } from "../tools/runFolder.js";
import { stagingBudgetOf } from "./toolTurnSpecification.js";
import type { TurnAdmission } from "./turnAdmission.js";

export interface ToolAdmissionContext {
  readonly configuration: ConnectorConfiguration;
  /** The paired server: the upload and read URLs must be on it. */
  readonly serverOrigin: ServerOrigin;
  readonly runtimeAvailable: (runtime: ToolRuntimeKind) => boolean;
  /** A runtime's tool file suffix, which its SDK files end in too, and the names its launcher takes. */
  readonly runtimeFiles: (runtime: ToolRuntimeKind) => { readonly suffix: string; readonly launcherNames: readonly string[] } | undefined;
  /** The PC owner's consent to this tool version and the SDK it brings; asked last, so only a turn that could run asks. */
  readonly consent: (turn: ToolRunStart) => ToolConsentCheck;
  /** Tool runs running here; a tool run holds no agent slot (connector.md CN-14). */
  readonly runningToolRunCount: number;
}

const accept: TurnAdmission = { kind: "accept" };
const bytesPerMegabyte = 1024 * 1024;

function reject(code: Extract<TurnAdmission, { kind: "reject" }>["code"], detail: string, retriable = false, pendingApproval?: PendingToolApproval): TurnAdmission {
  return { kind: "reject", code, detail, retriable, ...(pendingApproval === undefined ? {} : { pendingApproval }) };
}

type ModelUseProblem = { readonly code: "tool_runtime_unavailable" | "protocol_message_invalid"; readonly detail: string };

/**
 * Whether the run's model use is one this connector runs: none, or a local embedding model.
 * A local model not on this PC yet is fetched by the run, once the turn is accepted and so
 * consented to (`ModelProvisioner`, vector-search.md V-4).
 */
function modelUseProblem(run: ToolRun): ModelUseProblem | null {
  const model = run.model ?? null;
  switch (run.model_use) {
    case "none":
      return model === null ? null : { code: "protocol_message_invalid", detail: "A tool that uses no embedding model names one." };
    case "embedding":
      if (model === null) return { code: "protocol_message_invalid", detail: "An embedding tool's run names no model." };
      if (model.location !== "local") {
        return { code: "tool_runtime_unavailable", detail: "This connector runs embedding tools with a local model only; embeddings over an API go through GTA, which is not built yet." };
      }
      return null;
  }
}

/**
 * The checks before a tool turn is accepted (processes.md P-5, P-6). A rejected turn ran
 * nothing. What it runs must be exactly what the server pinned: `input_digest` over the whole
 * run, and the tool file's Git blob ID, which its reference must end in, so the owner's consent
 * to a reference covers only those bytes (`isToolVersionOfItsReference`). The SDK must fit a run folder of its runtime, and the
 * inputs this PC's staging limits, before anything is read. The PC owner's profile decides
 * whether reviewed tools run at all (`item_tools`, Q-81), and whether a tool may be given a
 * file from the profile's workspace (`item_tools_workspace`). An embedding tool runs only with
 * a local model, fetched once into the model folder (vector-search.md V-4). The owner's
 * consent decides whether this tool version, with this SDK, runs here (security review H-1;
 * design T-1).
 */
export function admitToolTurn(turn: ToolRunStart, context: ToolAdmissionContext): TurnAdmission {
  const { configuration } = context;
  const run = turn.run;
  if (turnInputDigest(run) !== turn.input_digest) {
    return reject("turn_input_digest_mismatch", "The tool run does not match its digest.");
  }
  if (!isToolVersionOfItsReference(run.tool)) {
    return reject("turn_input_digest_mismatch", "The tool file is not the version its reference names.");
  }

  if (turn.output_upload != null && !isOnServerOrigin(turn.output_upload.url, context.serverOrigin)) {
    return reject("protocol_message_invalid", "The turn's upload URL is not on the paired server's origin.");
  }
  if (turn.file_read != null && !isOnServerOrigin(turn.file_read.url, context.serverOrigin)) {
    return reject("protocol_message_invalid", "The turn's file read URL is not on the paired server's origin.");
  }
  if (Object.keys(run.file_sets).length > 0 && turn.file_read == null) {
    return reject("protocol_message_invalid", "The turn names file sets but no way to read them.");
  }

  const profile = configuration.permission_profiles[turn.permission_profile];
  if (profile === undefined) return reject("permission_profile_unknown", "No permission profile of that name on this PC.");
  if (profile.item_tools !== "allow") return reject("item_tools_denied", "The PC owner's profile does not let item tools run.");
  if (Object.keys(run.workspace_files).length > 0 && (profile.item_tools_workspace === "none" || profile.workspace === "")) {
    return reject("workspace_access_denied", "The tool reads a file from the workspace, and the PC owner's profile gives tools no workspace.");
  }

  const files = context.runtimeFiles(run.runtime);
  if (turn.route.runtime !== run.runtime || !context.runtimeAvailable(run.runtime) || files === undefined) {
    return reject("tool_runtime_unavailable", "This PC does not offer the tool's runtime.");
  }
  const namesProblem = runFolderNamesProblem({
    toolFileName: run.tool.file_name,
    toolFileSuffix: files.suffix,
    launcherNames: files.launcherNames,
    sdkNames: run.sdk.files.map((file) => file.name),
  });
  if (namesProblem !== null) return reject("protocol_message_invalid", namesProblem);
  const modelProblem = modelUseProblem(run);
  if (modelProblem !== null) return reject(modelProblem.code, modelProblem.detail);

  const budget = stagingBudgetOf(configuration);
  const sets = Object.values(run.file_sets).flatMap((reference) => (reference === undefined ? [] : [reference]));
  const declaredBytes = sets.reduce((sum, reference) => sum + reference.total_bytes, 0);
  const declaredFiles = sets.reduce((sum, reference) => sum + reference.file_count, 0);
  if (declaredBytes > budget.maximumBytes || declaredFiles > budget.maximumFiles) {
    return reject(
      "tool_input_unavailable",
      `The tool's inputs (${String(Math.ceil(declaredBytes / bytesPerMegabyte))} MiB in ${String(declaredFiles)} files) are larger than this PC lets a run stage (limits.maximum_staged_input_megabytes, limits.maximum_staged_input_files).`,
    );
  }

  if (context.runningToolRunCount >= configuration.limits.maximum_concurrent_tool_runs) {
    return reject("connector_busy", "No free tool run slot.", true);
  }
  const consent = context.consent(turn);
  switch (consent.decision) {
    case "run":
      return accept;
    case "denied":
      return reject("item_tools_denied", "The PC owner declined this tool version, or the tool helpers it brings, on this PC.");
    case "ask":
      // A wait, not a failure (TR-B1-01): the server sends the turn again, and it runs once approved.
      return reject(
        "tool_consent_required",
        `This tool version, or the tool helpers it brings, has not run on the host's PC before. Its owner approves it in the Thread, on the connector's approval page or with \`dmw-connector tools approve --server ${context.serverOrigin}\` (or \`just connector-approve-tool\`); the step runs once it is approved.`,
        true,
        consent.pending,
      );
  }
}

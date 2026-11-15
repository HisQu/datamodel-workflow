import os from "node:os";
import path from "node:path";

import type { ConnectorConfiguration } from "../config/loadConfiguration.js";
import type { PermissionProfileConfiguration } from "../config/generated/connectorConfiguration.js";
import type { ToolRunStart } from "../protocol/messages.js";
import type { StagingBudget } from "../tools/fileSets/stageFileSets.js";
import type { ToolOutputUploadPlan, ToolRunSpecification, ToolWorkspaceGrant } from "../tools/toolRunTypes.js";

const bytesPerMegabyte = 1024 * 1024;
/** Room in a `turn.finished` frame for everything but the outputs: envelope, digests, report. */
const resultFrameReserveBytes = 64 * 1024;

/**
 * What the runner needs for an admitted tool run: the files the server sent, the file sets to
 * stage, and the limits. The limits are the step's (the server narrowed them); the inline
 * result must also fit in one frame. The profile's workspace is granted only when the PC
 * owner opted in (`item_tools_workspace`, Q-81); a workspace file is read from it then, and
 * only then.
 */
export function toolRunSpecificationOf(turn: ToolRunStart, configuration: ConnectorConfiguration): ToolRunSpecification {
  const run = turn.run;
  const workspace = workspaceGrant(configuration.permission_profiles[turn.permission_profile], configuration);
  return {
    runId: turn.turn_id,
    runtime: run.runtime,
    tool: { name: run.tool.name, reference: run.tool.ref, fileName: run.tool.file_name, source: run.tool.text },
    sdk: { version: run.sdk.version, files: run.sdk.files.map((file) => ({ name: file.name, text: file.text })) },
    requestText: run.request.text,
    fileSets: run.file_sets,
    stagingBudget: stagingBudgetOf(configuration),
    model: run.model ?? null,
    workspaceFiles: Object.fromEntries(Object.entries(run.workspace_files).flatMap(([name, file]) => (file === undefined ? [] : [[name, file]]))),
    workspaceRoot: workspace?.path ?? null,
    maximumWorkspaceFileBytes: configuration.limits.maximum_workspace_input_megabytes * bytesPerMegabyte,
    limits: {
      timeoutMilliseconds: run.limits.timeout_seconds * 1000,
      memoryMegabytes: run.limits.memory_megabytes,
      maximumOutputBytes: run.limits.output_megabytes * bytesPerMegabyte,
      maximumResultBytes: configuration.limits.maximum_frame_bytes - resultFrameReserveBytes,
      threads: threadsPerToolRun(configuration),
    },
    workspace,
    uploads: uploadsOf(turn),
  };
}

/**
 * As many threads as the step has cores (#207's last box; slice 9 of the connector-setup draft,
 * built provisionally, awaiting acceptance): this PC's cores, as the system offers them to the
 * connector, shared among the tool runs it allows at once, so runs side by side don't start more
 * threads than there are cores. A numeric library otherwise starts one per core in every run.
 */
function threadsPerToolRun(configuration: ConnectorConfiguration): number {
  return Math.max(1, Math.floor(os.availableParallelism() / configuration.limits.maximum_concurrent_tool_runs));
}

/** What one run may stage on this PC, by the PC owner's settings (design A-6, A-19). */
export function stagingBudgetOf(configuration: ConnectorConfiguration): StagingBudget {
  return {
    maximumBytes: configuration.limits.maximum_staged_input_megabytes * bytesPerMegabyte,
    maximumFiles: configuration.limits.maximum_staged_input_files,
  };
}

function uploadsOf(turn: ToolRunStart): Readonly<Record<string, ToolOutputUploadPlan>> {
  return Object.fromEntries(
    Object.entries(turn.run.outputs).flatMap(([name, declaration]) => {
      const upload = declaration?.upload;
      return upload === undefined || upload === null ? [] : [[name, { field: upload.field, maximumBytes: upload.maximum_bytes }]];
    }),
  );
}

function workspaceGrant(profile: PermissionProfileConfiguration | undefined, configuration: ConnectorConfiguration): ToolWorkspaceGrant | null {
  if (profile === undefined || profile.item_tools_workspace === "none") return null;
  const workspace = configuration.workspaces[profile.workspace];
  if (workspace === undefined) return null;
  return { path: path.resolve(workspace.path), access: profile.item_tools_workspace };
}

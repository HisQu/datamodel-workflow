import path from "node:path";

import type { ConnectorConfiguration } from "../config/loadConfiguration.js";
import type { PermissionProfileConfiguration } from "../config/generated/connectorConfiguration.js";
import type { ToolTurnStart } from "../protocol/messages.js";
import type { JsonValue, ToolOutputUploadPlan, ToolRunSpecification, ToolWorkspaceGrant } from "../tools/toolRunTypes.js";

const bytesPerMegabyte = 1024 * 1024;
/** Room in a `turn.finished` frame for everything but the outputs: envelope, digests, report. */
const resultFrameReserveBytes = 64 * 1024;

/**
 * What the runner needs for an admitted tool turn. The limits are the step's (the server
 * narrowed them); the inline result must also fit in one frame. The profile's workspace
 * is granted only when the PC owner opted in (`item_tools_workspace`, Q-81); a
 * `workspace_file` input is read from it then, and only then.
 */
export function toolRunSpecificationOf(turn: ToolTurnStart, configuration: ConnectorConfiguration): ToolRunSpecification {
  const request = turn.tool;
  const workspace = workspaceGrant(configuration.permission_profiles[turn.permission_profile], configuration);
  return {
    runId: turn.turn_id,
    runtime: request.runtime,
    tool: { name: request.tool.name, reference: request.tool.ref, fileName: request.tool.file_name, source: request.tool.text },
    parameters: request.parameters as Readonly<Record<string, JsonValue>>,
    inputs: Object.fromEntries(
      Object.entries(request.inputs).flatMap(([name, input]) => (input === undefined || input.kind === "workspace_file" ? [] : [[name, input.value as JsonValue]])),
    ),
    model: request.model ?? null,
    workspaceFiles: workspaceFilesOf(turn),
    workspaceRoot: workspace?.path ?? null,
    maximumWorkspaceFileBytes: configuration.limits.maximum_workspace_input_megabytes * bytesPerMegabyte,
    limits: {
      timeoutMilliseconds: request.limits.timeout_seconds * 1000,
      memoryMegabytes: request.limits.memory_megabytes,
      maximumOutputBytes: request.limits.output_megabytes * bytesPerMegabyte,
      maximumResultBytes: configuration.limits.maximum_frame_bytes - resultFrameReserveBytes,
    },
    workspace,
    uploads: uploadsOf(turn),
  };
}

/** The `workspace_file` inputs: name to the path the participant gave. */
export function workspaceFilesOf(turn: ToolTurnStart): Readonly<Record<string, string>> {
  return Object.fromEntries(
    Object.entries(turn.tool.inputs).flatMap(([name, input]) => {
      if (input?.kind !== "workspace_file") return [];
      const value = input.value as { readonly path?: unknown } | null;
      return typeof value?.path === "string" ? [[name, value.path]] : [];
    }),
  );
}

function uploadsOf(turn: ToolTurnStart): Readonly<Record<string, ToolOutputUploadPlan>> {
  return Object.fromEntries(
    Object.entries(turn.tool.outputs).flatMap(([name, declaration]) => {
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

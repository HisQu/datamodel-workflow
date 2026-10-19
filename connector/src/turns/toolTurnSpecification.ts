import path from "node:path";

import type { ConnectorConfiguration } from "../config/loadConfiguration.js";
import type { PermissionProfileConfiguration } from "../config/generated/connectorConfiguration.js";
import type { ToolTurnStart } from "../protocol/messages.js";
import type { JsonValue, ToolRunSpecification, ToolWorkspaceGrant } from "../tools/toolRunTypes.js";

const bytesPerMegabyte = 1024 * 1024;
/** Room in a `turn.finished` frame for everything but the outputs: envelope, digests, report. */
const resultFrameReserveBytes = 64 * 1024;

/**
 * What the runner needs for an admitted tool turn. The limits are the step's (the server
 * narrowed them); the inline result must also fit in one frame. The profile's workspace
 * is granted only when the PC owner opted in (`item_tools_workspace`, Q-81).
 */
export function toolRunSpecificationOf(turn: ToolTurnStart, configuration: ConnectorConfiguration): ToolRunSpecification {
  const request = turn.tool;
  return {
    runId: turn.turn_id,
    runtime: request.runtime,
    tool: { name: request.tool.name, reference: request.tool.ref, fileName: request.tool.file_name, source: request.tool.text },
    parameters: request.parameters as Readonly<Record<string, JsonValue>>,
    inputs: Object.fromEntries(
      Object.entries(request.inputs).flatMap(([name, input]) => (input === undefined ? [] : [[name, input.value as JsonValue]])),
    ),
    limits: {
      timeoutMilliseconds: request.limits.timeout_seconds * 1000,
      memoryMegabytes: request.limits.memory_megabytes,
      maximumOutputBytes: request.limits.output_megabytes * bytesPerMegabyte,
      maximumResultBytes: configuration.limits.maximum_frame_bytes - resultFrameReserveBytes,
    },
    workspace: workspaceGrant(configuration.permission_profiles[turn.permission_profile], configuration),
  };
}

function workspaceGrant(profile: PermissionProfileConfiguration | undefined, configuration: ConnectorConfiguration): ToolWorkspaceGrant | null {
  if (profile === undefined || profile.item_tools_workspace === "none") return null;
  const workspace = configuration.workspaces[profile.workspace];
  if (workspace === undefined) return null;
  return { path: path.resolve(workspace.path), access: profile.item_tools_workspace };
}

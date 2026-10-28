import path from "node:path";

import type { ConnectorConfiguration } from "../config/loadConfiguration.js";
import type { Logger } from "../logging/logger.js";
import { carriedWheels } from "../packaged/bundledFiles.js";
import type { PinnedDownloads } from "../packaged/pinnedDownloads.js";
import { NodeToolRuntime } from "./node/nodeToolRuntime.js";
import { pythonEnvironmentsOf } from "./python/pythonEnvironments.js";
import { PythonToolRuntime } from "./python/pythonToolRuntime.js";
import { pinnedUvOf, UvProgram } from "./python/uvProgram.js";
import type { ToolRuntime } from "./toolRuntime.js";

/** Where Python tools' environments are kept, under the connector's data folder. */
export function toolEnvironmentsDirectory(dataDirectory: string): string {
  return path.join(dataDirectory, "tool-environments");
}

export interface OfferedToolRuntimes {
  readonly runtimes: readonly ToolRuntime[];
  /** Python tools' uv, for the PC's page; `null` when they are turned off. */
  readonly uv: UvProgram | null;
}

/**
 * The tool runtimes this PC offers: Node always (the connector's own), Python when
 * `[tool_runtimes.python]` is enabled and the PC has a uv, its own or the one versions.toml
 * pins for this system, downloaded when the first tool needs it (plan CI-4.6). A packaged
 * connector's tools install its carried first-party wheels. A PC with neither uv offers no
 * Python; its turns are refused with `tool_runtime_unavailable`.
 */
export async function offeredToolRuntimes(configuration: ConnectorConfiguration, dataDirectory: string, logger: Logger, downloads: PinnedDownloads): Promise<OfferedToolRuntimes> {
  const node = new NodeToolRuntime();
  const python = configuration.tool_runtimes.python;
  if (!python.enabled) return { runtimes: [node], uv: null };
  const uv = await UvProgram.find({ configured: python.uv, pinned: pinnedUvOf(dataDirectory), downloads });
  const environments = pythonEnvironmentsOf(python, toolEnvironmentsDirectory(dataDirectory), logger.child({ component: "python_environments" }), "tools", { uv, carriedWheels: carriedWheels() });
  const runtime = PythonToolRuntime.offer(uv, environments);
  if (runtime === null) {
    logger.log("warn", "python_runtime_unavailable", { reason: "uv_not_found" });
    return { runtimes: [node], uv };
  }
  logger.log("info", "python_runtime_offered", { uv: runtime.identity.runtime_version, ready: uv.readiness().kind === "ready" });
  return { runtimes: [node, runtime], uv };
}

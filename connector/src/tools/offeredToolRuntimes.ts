import path from "node:path";

import type { ConnectorConfiguration } from "../config/loadConfiguration.js";
import type { Logger } from "../logging/logger.js";
import { NodeToolRuntime } from "./node/nodeToolRuntime.js";
import { pythonEnvironmentsOf } from "./python/pythonEnvironments.js";
import { PythonToolRuntime } from "./python/pythonToolRuntime.js";
import type { ToolRuntime } from "./toolRuntime.js";

/** Where Python tools' environments are kept, under the connector's data folder. */
export function toolEnvironmentsDirectory(dataDirectory: string): string {
  return path.join(dataDirectory, "tool-environments");
}

/**
 * The tool runtimes this PC offers: Node always (the connector's own), Python when
 * `[tool_runtimes.python]` is enabled and its uv starts. A PC without uv simply offers no
 * Python; its turns are refused with `tool_runtime_unavailable`.
 */
export async function offeredToolRuntimes(configuration: ConnectorConfiguration, dataDirectory: string, logger: Logger): Promise<ToolRuntime[]> {
  const runtimes: ToolRuntime[] = [new NodeToolRuntime()];
  const python = configuration.tool_runtimes.python;
  if (!python.enabled) return runtimes;
  const environments = pythonEnvironmentsOf(python, toolEnvironmentsDirectory(dataDirectory), logger.child({ component: "python_environments" }), "tools");
  const runtime = await PythonToolRuntime.detect(python.uv, environments);
  if (runtime === null) {
    logger.log("warn", "python_runtime_unavailable", { reason: "uv_not_found" });
    return runtimes;
  }
  logger.log("info", "python_runtime_ready", { uv: runtime.identity.runtime_version });
  return [...runtimes, runtime];
}

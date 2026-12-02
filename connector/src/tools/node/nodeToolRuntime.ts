import path from "node:path";

import { bundledFilePath } from "../../packaged/bundledFiles.js";
import { isPackaged, selfCommand } from "../../packaged/packagedRuntime.js";
import type { ProcessLaunch } from "../../childProcess/processTree.js";
import type { RunFolder } from "../runFolder.js";
import { toolEnvironment } from "../toolEnvironment.js";
import type { FailureMarkers, PreparedRuntime, RunAccess, RunFolderSupportFile, RuntimePreparation, ToolRuntime } from "../toolRuntime.js";
import type { RuntimeIdentity, ToolModelIdentity, ToolRunLimits, ToolRuntimeKind } from "../toolRunTypes.js";

const launcherName = "dmw_node_launcher.mjs";
const nodeLauncher: RunFolderSupportFile = {
  get sourcePath() {
    return bundledFilePath("tool-launchers/node/dmw_node_launcher.mjs");
  },
  name: launcherName,
};

/** V8's message at `--max-old-space-size`, and the permission model's error code. */
const nodeFailureMarkers: FailureMarkers = {
  memoryExhausted: ["JavaScript heap out of memory", "Reached heap limit"],
  accessDenied: ["ERR_ACCESS_DENIED"],
  // The Node SDK refuses by throwing, as a bug does, and its launcher marks nothing yet.
  refusalLine: null,
};

/**
 * The first tool runtime (processes.md P-6): the connector's own Node with the permission
 * model on. Read access to the granted paths only, write access to `out/` (and an opted-in
 * workspace) only; no child processes, workers, add-ons, WASI or inspector, because none is
 * granted. The heap is capped by the run's memory limit. The connector's launcher starts the
 * tool, so it ends with the connector whatever SDK the run brought (CN-12). Node 24's
 * permission model does not govern sockets; review is that boundary (ADR-0015).
 */
export class NodeToolRuntime implements ToolRuntime, PreparedRuntime {
  readonly kind: ToolRuntimeKind = "node";
  readonly identity: RuntimeIdentity = { runtime: "node", runtime_version: process.versions.node };
  readonly toolFileSuffix = ".mjs";
  readonly launcherFiles: readonly RunFolderSupportFile[] = [nodeLauncher];
  readonly failureMarkers = nodeFailureMarkers;

  /** Node tools import only Node's built-ins and the SDK: nothing to install. */
  prepare(): Promise<RuntimePreparation> {
    return Promise.resolve({ kind: "ready", prepared: this });
  }

  /** Node tools carry no embedding package to fetch a model with. */
  modelFetch(_model: ToolModelIdentity, _modelDirectory: string): ProcessLaunch | null {
    return null;
  }

  launch(folder: RunFolder, limits: ToolRunLimits, access: RunAccess): ProcessLaunch {
    const flags = [
      "--permission",
      ...access.readPaths.map((readPath) => `--allow-fs-read=${readPath}`),
      ...access.writePaths.map((writePath) => `--allow-fs-write=${writePath}`),
      `--max-old-space-size=${String(limits.memoryMegabytes)}`,
    ];
    const launcher = path.join(folder.path, launcherName);
    if (!isPackaged()) {
      return { command: process.execPath, args: [...flags, launcher, folder.toolFile], cwd: folder.path, environment: toolEnvironment(folder.path) };
    }
    // The single executable takes no Node flags on its command line, but it honours
    // NODE_OPTIONS (plan CI-2.2), so the same permission flags arrive there.
    const tool = selfCommand(["__node-tool", launcher, folder.toolFile]);
    return {
      command: tool.command,
      args: [...tool.args],
      cwd: folder.path,
      environment: toolEnvironment(folder.path, { NODE_OPTIONS: nodeOptionsOf(flags) }),
    };
  }
}

/**
 * Flags as one NODE_OPTIONS value. Node splits it at spaces outside double quotes and reads a
 * backslash inside them as an escape, so each flag is quoted with `\` and `"` escaped.
 */
export function nodeOptionsOf(flags: readonly string[]): string {
  return flags.map((flag) => `"${flag.replaceAll("\\", "\\\\").replaceAll('"', '\\"')}"`).join(" ");
}

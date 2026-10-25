import { fileURLToPath } from "node:url";

import type { ProcessLaunch } from "../../childProcess/processTree.js";
import type { RunFolder } from "../runFolder.js";
import { toolEnvironment } from "../toolEnvironment.js";
import type { FailureMarkers, PreparedRuntime, RunAccess, RunFolderSupportFile, RuntimePreparation, ToolRuntime } from "../toolRuntime.js";
import type { ToolRunLimits, ToolRuntimeIdentity, ToolRuntimeKind } from "../toolRunTypes.js";

/** The version `tool-sdk/node/dmw-tool-sdk.mjs` declares as `sdkVersion`. */
export const nodeToolSdkVersion = "dmw-tool-sdk/1";

const nodeToolSdk: RunFolderSupportFile = {
  sourcePath: fileURLToPath(new URL("../../../tool-sdk/node/dmw-tool-sdk.mjs", import.meta.url)),
  name: "dmw-tool-sdk.mjs",
};

/** V8's message at `--max-old-space-size`, and the permission model's error code. */
const nodeFailureMarkers: FailureMarkers = {
  memoryExhausted: ["JavaScript heap out of memory", "Reached heap limit"],
  accessDenied: ["ERR_ACCESS_DENIED"],
};

/**
 * The first tool runtime (processes.md P-6): the connector's own Node with the permission
 * model on. Read access to the granted paths only, write access to `out/` (and an opted-in
 * workspace) only; no child processes, workers, add-ons, WASI or inspector, because none is
 * granted. The heap is capped by the run's memory limit. Node 24's permission model does
 * not govern sockets; review is that boundary (ADR-0015).
 */
export class NodeToolRuntime implements ToolRuntime, PreparedRuntime {
  readonly kind: ToolRuntimeKind = "node";
  readonly identity: ToolRuntimeIdentity = { runtime: "node", runtime_version: process.versions.node, sdk_version: nodeToolSdkVersion };
  readonly toolFileSuffix = ".mjs";
  readonly supportFiles: readonly RunFolderSupportFile[] = [nodeToolSdk];
  readonly failureMarkers = nodeFailureMarkers;

  /** Node tools import only Node's built-ins and the SDK: nothing to install. */
  prepare(): Promise<RuntimePreparation> {
    return Promise.resolve({ kind: "ready", prepared: this });
  }

  launch(folder: RunFolder, limits: ToolRunLimits, access: RunAccess): ProcessLaunch {
    return {
      command: process.execPath,
      args: [
        "--permission",
        ...access.readPaths.map((readPath) => `--allow-fs-read=${readPath}`),
        ...access.writePaths.map((writePath) => `--allow-fs-write=${writePath}`),
        `--max-old-space-size=${limits.memoryMegabytes}`,
        folder.toolFile,
      ],
      cwd: folder.path,
      environment: toolEnvironment(folder.path),
    };
  }
}

import { bundledFilePath } from "../../packaged/bundledFiles.js";
import { isPackaged, selfCommand } from "../../packaged/packagedRuntime.js";
import type { ProcessLaunch } from "../../childProcess/processTree.js";
import type { RunFolder } from "../runFolder.js";
import { toolEnvironment } from "../toolEnvironment.js";
import type { FailureMarkers, PreparedRuntime, RunAccess, RunFolderSupportFile, RuntimePreparation, ToolRuntime } from "../toolRuntime.js";
import type { ToolModelIdentity, ToolRunLimits, ToolRuntimeIdentity, ToolRuntimeKind } from "../toolRunTypes.js";

/** The version `tool-sdk/node/dmw-tool-sdk.mjs` declares as `sdkVersion`. */
export const nodeToolSdkVersion = "dmw-tool-sdk/1";

const nodeToolSdk: RunFolderSupportFile = {
  get sourcePath() {
    return bundledFilePath("tool-sdk/node/dmw-tool-sdk.mjs");
  },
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
    if (!isPackaged()) {
      return { command: process.execPath, args: [...flags, folder.toolFile], cwd: folder.path, environment: toolEnvironment(folder.path) };
    }
    // The single executable takes no Node flags on its command line, but it honours
    // NODE_OPTIONS (plan CI-2.2), so the same permission flags arrive there.
    const tool = selfCommand(["__node-tool", folder.toolFile]);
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

import path from "node:path";
import { bundledFilePath } from "../../packaged/bundledFiles.js";

import { childEnvironment } from "../../childProcess/environment.js";
import type { ProcessLaunch } from "../../childProcess/processTree.js";
import type { RunFolder } from "../runFolder.js";
import { toolEnvironment } from "../toolEnvironment.js";
import type { FailureMarkers, PreparedRuntime, RunAccess, RunFolderSupportFile, RuntimePreparation, ToolRuntime } from "../toolRuntime.js";
import type { ToolModelIdentity, ToolRunLimits, ToolRuntimeIdentity, ToolRuntimeKind } from "../toolRunTypes.js";
import { ToolEnvironmentRefused, type PythonEnvironment, type PythonEnvironments } from "./pythonEnvironments.js";
import { readScriptMetadata } from "./scriptMetadata.js";
import type { UvProgram } from "./uvProgram.js";

/** The version `tool-sdk/python/dmw_tool_sdk.py` declares as `sdk_version`. */
export const pythonToolSdkVersion = "dmw-tool-sdk/1";

const launcherName = "dmw_tool_launcher.py";
const pythonSupportFiles: readonly RunFolderSupportFile[] = [
  { get sourcePath() { return bundledFilePath("tool-sdk/python/dmw_tool_sdk.py"); }, name: "dmw_tool_sdk.py" },
  { get sourcePath() { return bundledFilePath("tool-sdk/python/dmw_tool_launcher.py"); }, name: launcherName },
];

/** Python's message when an allocation fails at the limit, and the launcher's refusal. */
const pythonFailureMarkers: FailureMarkers = {
  memoryExhausted: ["MemoryError"],
  accessDenied: ["DMW_ACCESS_DENIED"],
};

/**
 * The second tool runtime (processes.md P-6): a Python interpreter in the tool's own
 * locked environment, installed with uv from the tool's PEP 723 block before its time
 * starts (`PythonEnvironments`). The process starts isolated (`-I`: no user site, no
 * `PYTHON*` variables, no script folder on the path; `-B`: no bytecode written) with the
 * same empty environment as every runtime, through `dmw_tool_launcher.py`, which caps
 * memory (a Windows job object, `RLIMIT_AS` elsewhere), allows no child process on
 * Windows, and refuses by declaration what the run was not granted. That guard is weaker
 * than Node's permission model: review stays the boundary (ADR-0015).
 */
export class PythonToolRuntime implements ToolRuntime {
  readonly kind: ToolRuntimeKind = "python";
  readonly identity: ToolRuntimeIdentity;
  readonly toolFileSuffix = ".py";
  readonly supportFiles = pythonSupportFiles;
  readonly failureMarkers = pythonFailureMarkers;

  /** Use `PythonToolRuntime.offer`, which asks uv first. */
  private constructor(
    private readonly environments: PythonEnvironments,
    uvVersion: string,
  ) {
    this.identity = { runtime: "python", runtime_version: uvVersion, sdk_version: pythonToolSdkVersion };
  }

  /**
   * The runtime, or `null` when this PC has no uv and DMW pins none for it: then this PC
   * offers no Python. A pinned uv not downloaded yet comes when the first tool needs it,
   * before the tool's time starts (`environments` ask `uv` for it).
   */
  static offer(uv: UvProgram, environments: PythonEnvironments): PythonToolRuntime | null {
    const version = uv.runtimeVersion;
    return version === null ? null : new PythonToolRuntime(environments, version);
  }

  async prepare(toolSource: string, stopSignal: AbortSignal): Promise<RuntimePreparation> {
    const reading = readScriptMetadata(toolSource);
    if (reading.kind === "invalid") return { kind: "failed", detail: reading.problem };
    try {
      return { kind: "ready", prepared: preparedRuntime(await this.environments.ensure(reading.metadata, stopSignal)) };
    } catch (error) {
      const { message } = error as Error;
      return error instanceof ToolEnvironmentRefused ? { kind: "failed", detail: message, problem: message } : { kind: "failed", detail: message };
    }
  }
}

function preparedRuntime(environment: PythonEnvironment): PreparedRuntime {
  return {
    identity: { runtime: "python", runtime_version: environment.pythonVersion, sdk_version: pythonToolSdkVersion, environment_digest: environment.environmentDigest },
    launch(folder: RunFolder, limits: ToolRunLimits, access: RunAccess): ProcessLaunch {
      return {
        command: environment.interpreter,
        args: ["-I", "-B", "-X", "utf8", path.join(folder.path, launcherName), folder.toolFile],
        cwd: folder.path,
        environment: toolEnvironment(folder.path, {
          DMW_MEMORY_LIMIT_MEGABYTES: String(limits.memoryMegabytes),
          DMW_READ_PATHS: JSON.stringify(access.readPaths),
          DMW_WRITE_PATHS: JSON.stringify(access.writePaths),
          // Python's `tempfile` and the libraries a tool uses need a temporary folder.
          TMP: folder.temporaryDirectory,
          TEMP: folder.temporaryDirectory,
          TMPDIR: folder.temporaryDirectory,
          // Without a locale, Python on Linux would set this itself (PEP 538); set it here, the same everywhere.
          ...(process.platform === "win32" ? {} : { LC_CTYPE: "C.UTF-8" }),
        }),
      };
    },
    // The tool's own environment carries the Embedding package its header pins, so the fetch is
    // that package's (`embedding model fetch`), at exactly the revision the header names.
    modelFetch(model: ToolModelIdentity, modelDirectory: string): ProcessLaunch {
      return {
        command: environment.interpreter,
        args: ["-I", "-m", "embedding.cli", "model", "fetch", "--model-cache", modelDirectory, "--model-id", model.id, "--model-revision", model.revision],
        cwd: modelDirectory,
        environment: childEnvironment({ kind: "model_fetch" }, { HF_HUB_DISABLE_TELEMETRY: "1", HF_HUB_DISABLE_PROGRESS_BARS: "1" }),
      };
    },
  };
}

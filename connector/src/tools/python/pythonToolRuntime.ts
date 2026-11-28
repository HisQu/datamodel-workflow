import path from "node:path";
import { bundledFilePath } from "../../packaged/bundledFiles.js";

import { childEnvironment } from "../../childProcess/environment.js";
import type { ProcessLaunch } from "../../childProcess/processTree.js";
import type { RunFolder } from "../runFolder.js";
import { toolEnvironment } from "../toolEnvironment.js";
import type { FailureMarkers, PreparedRuntime, RunAccess, RunFolderSupportFile, RuntimePreparation, ToolRuntime } from "../toolRuntime.js";
import type { RuntimeIdentity, ToolModelIdentity, ToolRunLimits, ToolRuntimeKind } from "../toolRunTypes.js";
import { ToolSetupFailure, type PythonEnvironment, type PythonEnvironments } from "./pythonEnvironments.js";
import { readScriptMetadata } from "./scriptMetadata.js";
import type { UvProgram } from "./uvProgram.js";

const launcherName = "dmw_tool_launcher.py";
/** The launcher is the sandbox's part of a Python run: the connector's own, never sent. */
const pythonLauncherFiles: readonly RunFolderSupportFile[] = [
  { get sourcePath() { return bundledFilePath("tool-launchers/python/dmw_tool_launcher.py"); }, name: launcherName },
];

/** The thread pools of the numeric libraries tools use: OpenMP (PyTorch too), MKL, OpenBLAS, Accelerate, numexpr, Rust's rayon. */
const threadPoolVariables = ["OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS", "RAYON_NUM_THREADS"] as const;

/** Python's message when an allocation fails at the limit, and the launcher's refusal. */
export const pythonFailureMarkers: FailureMarkers = {
  memoryExhausted: ["MemoryError"],
  accessDenied: ["DMW_ACCESS_DENIED"],
  // The SDK's refusals are `SystemExit(message)`: Python writes the message alone and exits with 1.
  refusal: { exitCode: 1, unlessSeen: ["Traceback (most recent call last):"] },
};

/**
 * The second tool runtime (processes.md P-6): a Python interpreter in the tool's own
 * locked environment, installed with uv from the tool's PEP 723 block before its time
 * starts (`PythonEnvironments`). The process starts isolated (`-I`: no user site, no
 * `PYTHON*` variables, no script folder on the path; `-B`: no bytecode written) with the
 * same empty environment as every runtime, through `dmw_tool_launcher.py`, which caps
 * memory (a Windows job object; elsewhere it supervises the tool and ends it past its
 * limit on resident memory), allows no child process on Windows, and refuses by
 * declaration what the run was not granted. That guard is weaker than Node's permission
 * model: review stays the boundary (ADR-0015).
 */
export class PythonToolRuntime implements ToolRuntime {
  readonly kind: ToolRuntimeKind = "python";
  readonly identity: RuntimeIdentity;
  readonly toolFileSuffix = ".py";
  readonly launcherFiles = pythonLauncherFiles;
  readonly failureMarkers = pythonFailureMarkers;

  /** Use `PythonToolRuntime.offer`, which asks uv first. */
  private constructor(
    private readonly environments: PythonEnvironments,
    uvVersion: string,
  ) {
    this.identity = { runtime: "python", runtime_version: uvVersion };
  }

  /**
   * The runtime, or `null` when DMW pins no uv for this system: then this PC offers no
   * Python. A pinned uv not downloaded yet comes when the first tool needs it,
   * before the tool's time starts (`environments` ask `uv` for it).
   */
  static offer(uv: Pick<UvProgram, "runtimeVersion">, environments: PythonEnvironments): PythonToolRuntime | null {
    const version = uv.runtimeVersion;
    return version === null ? null : new PythonToolRuntime(environments, version);
  }

  async prepare(toolSource: string, stopSignal: AbortSignal): Promise<RuntimePreparation> {
    const reading = readScriptMetadata(toolSource);
    if (reading.kind === "invalid") return { kind: "failed", detail: reading.cause === undefined ? reading.problem : `${reading.problem} ${reading.cause}`, problem: reading.problem };
    try {
      return { kind: "ready", prepared: preparedRuntime(await this.environments.ensure(reading.metadata, stopSignal)) };
    } catch (error) {
      // The Run gets DMW's words for the cause, never uv's or another program's (D-4); the PC's log keeps theirs.
      if (error instanceof ToolSetupFailure) {
        const setupCause = error.setupCause === null ? {} : { setupCause: error.setupCause };
        return { kind: "failed", detail: `${error.message} uv: ${error.uvMessage.trim().slice(-2000)}`, problem: error.message, ...setupCause };
      }
      return { kind: "failed", detail: (error as Error).message };
    }
  }
}

function preparedRuntime(environment: PythonEnvironment): PreparedRuntime {
  return {
    identity: { runtime: "python", runtime_version: environment.pythonVersion, environment_digest: environment.environmentDigest },
    launch(folder: RunFolder, limits: ToolRunLimits, access: RunAccess): ProcessLaunch {
      return {
        command: environment.interpreter,
        args: ["-I", "-B", "-X", "utf8", path.join(folder.path, launcherName), folder.toolFile],
        cwd: folder.path,
        environment: toolEnvironment(folder.path, {
          DMW_MEMORY_LIMIT_MEGABYTES: String(limits.memoryMegabytes),
          ...Object.fromEntries(threadPoolVariables.map((variable) => [variable, String(limits.threads)])),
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

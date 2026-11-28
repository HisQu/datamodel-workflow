import type { ProcessLaunch } from "../childProcess/processTree.js";
import type { RunFolder } from "./runFolder.js";
import type { RuntimeIdentity, ToolModelIdentity, ToolRunLimits, ToolRuntimeKind, ToolSetupCause } from "./toolRunTypes.js";

/** A file the runtime puts into every run folder beside the tool: its launcher, the connector's own. */
export interface RunFolderSupportFile {
  /** The file as shipped with the connector. */
  readonly sourcePath: string;
  /** Its name in the run folder. */
  readonly name: string;
}

/**
 * What the tool process may touch, by declaration. Always the run folder (read) and `out/`
 * (write); the profile's workspace only when the PC owner opted in (Q-81).
 */
export interface RunAccess {
  readonly readPaths: readonly string[];
  readonly writePaths: readonly string[];
}

/**
 * Text a runtime prints to stderr when it ends for a reason the connector reports by name.
 * A tool's own output could contain the same text; it only matters after a failed exit.
 */
export interface FailureMarkers {
  readonly memoryExhausted: readonly string[];
  readonly accessDenied: readonly string[];
  /**
   * How the runtime's tools refuse in their own words, or `null` where they have no such way
   * (E13). A run that exits with `exitCode`, and whose stderr never showed one of `unlessSeen`
   * (a crash's trace), ends with its refusal as the last line of stderr.
   */
  readonly refusal: { readonly exitCode: number; readonly unlessSeen: readonly string[] } | null;
}

/** A runtime made ready for one tool version: its identity and how to start the process. */
export interface PreparedRuntime {
  /** Recorded with the run (invariant 2); a Python tool's names its environment. */
  readonly identity: RuntimeIdentity;
  /**
   * The process for one run: the program, its confinement to `access` and the memory
   * limit. Its environment must come from `toolEnvironment` (empty, invariant 3).
   */
  launch(folder: RunFolder, limits: ToolRunLimits, access: RunAccess): ProcessLaunch;
  /**
   * The process that fetches a local model the tool names into `modelDirectory`, and runs
   * there, outside the tool's confinement, with the Embedding component's own fetch (NFR-17);
   * `null` where this runtime has none.
   */
  modelFetch(model: ToolModelIdentity, modelDirectory: string): ProcessLaunch | null;
}

export type RuntimePreparation =
  | { readonly kind: "ready"; readonly prepared: PreparedRuntime }
  /** `detail` stays in the local log; `problem`, when set, names no local path and goes to the server with its `setupCause`. */
  | { readonly kind: "failed"; readonly detail: string; readonly problem?: string; readonly setupCause?: ToolSetupCause };

/**
 * One way of running a tool process (processes.md P-2 `runtime`). Everything around the
 * process is the `ToolRunner`'s and the same for every runtime: the run folder, the files
 * the server sent, `run.json`, the empty environment, the wall-time and output limits, the
 * process-tree kill, the journal. A runtime contributes only what differs: what a tool
 * version needs before it runs (Python: its locked environment), how the process is started
 * and confined (its launcher), its identity and how it reports running out of memory or
 * being denied a file. The SDK a tool imports is the server's, sent with each run.
 */
export interface ToolRuntime {
  readonly kind: ToolRuntimeKind;
  /** The runtime without a tool: what the journal records when a turn is accepted. */
  readonly identity: RuntimeIdentity;
  /** The tool file's suffix for this runtime (P-2: the runtime must match it); SDK files end in it too. */
  readonly toolFileSuffix: string;
  readonly launcherFiles: readonly RunFolderSupportFile[];
  readonly failureMarkers: FailureMarkers;
  /** Readies the runtime for this tool file, before the tool's own time starts. */
  prepare(toolSource: string, stopSignal: AbortSignal): Promise<RuntimePreparation>;
}

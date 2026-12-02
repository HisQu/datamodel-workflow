import fs from "node:fs";
import path from "node:path";

import type { Logger } from "../logging/logger.js";
import type { StagedFileSet } from "../protocol/generated/runFile.js";
import { FileCache } from "./fileSets/fileCache.js";
import { FileSetStagingRefused, type FileSetReader } from "./fileSets/fileSetReader.js";
import { stageFileSets } from "./fileSets/stageFileSets.js";
import { ensureToolLocalData, toolLocalData, type ToolLocalData } from "./localData.js";
import { ModelProvisioner } from "./modelProvisioning.js";
import { uploadOutputFiles } from "./outputUploads.js";
import { runFileOf } from "./runFile.js";
import { directoryBytes, prepareRunFolder, removeRunFolder, writeRunFile, type RunFolder } from "./runFolder.js";
import { sdkDigestOf } from "./sdkIdentity.js";
import { readToolResult } from "./toolIoFormat.js";
import { runToolProcess, type ToolProcessExit } from "./toolProcess.js";
import type { PreparedRuntime, RunAccess, ToolRuntime } from "./toolRuntime.js";
import type {
  JsonValue,
  RuntimeIdentity,
  ToolInputFileReport,
  ToolOutputUploader,
  ToolRunLimits,
  ToolRunOutcome,
  ToolRunResult,
  ToolRunSpecification,
  ToolRuntimeKind,
} from "./toolRunTypes.js";
import { stageWorkspaceFiles } from "./workspaceInputs.js";
import { watchWorkProgress, type ToolRunProgress } from "./workProgress.js";

export interface ToolRunnerOptions {
  readonly dataDirectory: string;
  /** The runtimes this PC offers; a run in any other is refused. */
  readonly runtimes: readonly ToolRuntime[];
  /** The end of stderr kept in the local log (`limits.maximum_tool_stderr_log_bytes`). */
  readonly stderrLogBytes: number;
  readonly logger: Logger;
  /** How often `out/` is measured while the tool runs. */
  readonly outputCheckMilliseconds?: number;
  /** How often the tool's count of its work is read (F67: "every second or so"). */
  readonly progressCheckMilliseconds?: number;
  /** What the cache of staged files may hold on this PC (`[cache] maximum_megabytes`). */
  readonly maximumFileCacheBytes?: number;
  /** How long fetching a model a tool names may take (`[tool_runtimes.python] install_timeout_seconds`). */
  readonly modelFetchTimeoutMilliseconds: number;
  /** The most one model fetch may download (default 8 GiB); tests lower it. */
  readonly maximumModelBytes?: number;
}

const defaultOutputCheckMilliseconds = 250;
const defaultProgressCheckMilliseconds = 1000;
const noInputFiles: Readonly<Record<string, ToolInputFileReport>> = {};

/**
 * Runs reviewed tools on this PC (processes.md P-6, ADR-0015), whatever their runtime and
 * whatever their files mean: the runtime readied for the tool version (a Python tool's
 * locked environment), a new run folder with the runtime's launcher and what the server sent
 * (the tool, its SDK, `request.json`), the workspace files copied in, the file sets staged and
 * checked, `run.json`, the runtime's confined process under the run's limits, the result read
 * from `out/result.json`, large outputs uploaded, the folder deleted. It never throws for a
 * tool's failure.
 */
export class ToolRunner {
  private readonly runtimes: ReadonlyMap<ToolRuntimeKind, ToolRuntime>;
  private readonly localData: ToolLocalData;
  private readonly fileCache: FileCache;
  private readonly models: ModelProvisioner;

  constructor(private readonly options: ToolRunnerOptions) {
    this.runtimes = new Map(options.runtimes.map((runtime) => [runtime.kind, runtime]));
    this.localData = toolLocalData(options.dataDirectory);
    ensureToolLocalData(this.localData);
    // The folder keeps its earlier name: the files it held are kept under their new keys (`FileCache`).
    this.fileCache = new FileCache(path.join(options.dataDirectory, "source-cache"), options.maximumFileCacheBytes ?? 512 * 1024 * 1024);
    this.models = new ModelProvisioner({
      localData: this.localData,
      timeoutMilliseconds: options.modelFetchTimeoutMilliseconds,
      logger: options.logger,
      ...(options.progressCheckMilliseconds === undefined ? {} : { progressCheckMilliseconds: options.progressCheckMilliseconds }),
      ...(options.maximumModelBytes === undefined ? {} : { maximumModelBytes: options.maximumModelBytes }),
    });
  }

  /** The runtime's identity without a tool, or `undefined` when this PC does not offer it. */
  identityOf(kind: ToolRuntimeKind): RuntimeIdentity | undefined {
    return this.runtimes.get(kind)?.identity;
  }

  /** The suffix of a tool file, and of SDK files, for a runtime this PC offers. */
  toolFileSuffixOf(kind: ToolRuntimeKind): string | undefined {
    return this.runtimes.get(kind)?.toolFileSuffix;
  }

  /** The names this runtime's launcher takes in a run folder. */
  launcherNamesOf(kind: ToolRuntimeKind): readonly string[] {
    return this.runtimes.get(kind)?.launcherFiles.map((file) => file.name) ?? [];
  }

  /**
   * `onProgress` receives the bytes of a model fetched for the run, then each new count the
   * tool reports of its work while it runs.
   */
  async run(
    specification: ToolRunSpecification,
    stopSignal: AbortSignal,
    uploader: ToolOutputUploader | null = null,
    fileReader: FileSetReader | null = null,
    onProgress: ((progress: ToolRunProgress) => void) | null = null,
  ): Promise<ToolRunResult> {
    const ended = (outcome: ToolRunOutcome, runtime: RuntimeIdentity | null, sdkDigest: string | null = null, inputFiles = noInputFiles): ToolRunResult =>
      ({ outcome, runtime, sdkDigest, inputFiles });
    const runtime = this.runtimes.get(specification.runtime);
    if (runtime === undefined) return ended(failed("runtime_unavailable"), null);
    const preparation = await runtime.prepare(specification.tool.source, stopSignal);
    if (preparation.kind === "failed") {
      this.options.logger.log("warn", "tool_runtime_not_ready", { turn_id: specification.runId, runtime: runtime.kind, detail: preparation.detail });
      if (stopSignal.aborted) return ended({ kind: "stopped" }, runtime.identity);
      const failure = failed("environment_failed", null, preparation.problem);
      return ended(preparation.setupCause === undefined ? failure : { ...failure, setupCause: preparation.setupCause }, runtime.identity);
    }
    const prepared = preparation.prepared;
    // Before the tool's own time starts, as its environment is: a model it names comes once per PC (V-4).
    if (specification.model !== null) {
      const { model } = specification;
      // Changed from the callback, so kept in an object the compiler does not narrow.
      const download = { received: null as number | null };
      const provisioning = await this.models.ensure(model, prepared.modelFetch(model, this.localData.modelDirectory), stopSignal, (receivedBytes) => {
        download.received = receivedBytes;
        onProgress?.({ kind: "model_download", model, receivedBytes, finished: false });
      });
      if (provisioning.kind === "stopped") return ended({ kind: "stopped" }, prepared.identity);
      if (provisioning.kind === "failed") return ended(failed("model_unavailable", null, provisioning.problem), prepared.identity);
      // The download is over where the tool starts; whether the tool then counts its work is its own.
      if (download.received !== null) onProgress?.({ kind: "model_download", model, receivedBytes: download.received, finished: true });
    }
    const runSignal = AbortSignal.any([stopSignal, AbortSignal.timeout(specification.limits.timeoutMilliseconds)]);
    const sdkDigest = sdkDigestOf(specification.sdk.files);
    const folder = prepareRunFolder(this.options.dataDirectory, specification.runId, {
      toolFileName: specification.tool.fileName,
      toolFileSuffix: runtime.toolFileSuffix,
      toolSource: specification.tool.source,
      launcherFiles: runtime.launcherFiles,
      sdkFiles: specification.sdk.files,
      requestText: specification.requestText,
    });
    try {
      const staged = await stageWorkspaceFiles(folder, specification.workspaceFiles, specification.workspaceRoot, specification.maximumWorkspaceFileBytes);
      if (staged.kind === "unavailable") {
        return ended(failed("input_unavailable", null, `Input '${staged.input}': ${staged.detail}`), prepared.identity, sdkDigest);
      }
      let fileSets: Readonly<Record<string, StagedFileSet>>;
      try {
        fileSets = await stageFileSets(
          { inputDirectory: folder.inputDirectory, listingDirectory: folder.listingDirectory },
          specification.fileSets,
          fileReader,
          this.fileCache,
          specification.stagingBudget,
          runSignal,
        );
      } catch (error) {
        if (runSignal.aborted) return ended({ kind: stopSignal.aborted ? "stopped" : "timed_out" }, prepared.identity, sdkDigest, staged.reports);
        // A refusal in DMW's words goes to the Run; any other exception's own text (a parser's, the file system's) stays in the PC's log.
        if (error instanceof FileSetStagingRefused) return ended(failed("input_unavailable", null, error.message), prepared.identity, sdkDigest, staged.reports);
        this.options.logger.log("warn", "tool_input_staging_failed", { turn_id: specification.runId, detail: (error as Error).message });
        return ended(failed("input_unavailable", null, "A file set the tool needs could not be staged on this PC; the connector's log says why."), prepared.identity, sdkDigest, staged.reports);
      }
      writeRunFile(folder, runFileOf(folder, this.localData, specification.workspace, staged.values, fileSets));
      const executed = await this.runProcess(specification, runtime, prepared, folder, runSignal, onProgress);
      const outcome = runSignal.aborted && !stopSignal.aborted ? { kind: "timed_out" as const } : executed;
      const uploaded = outcome.kind === "completed" ? await this.upload(specification, folder, outcome.outputs, uploader, runSignal) : outcome;
      return ended(uploaded, prepared.identity, sdkDigest, staged.reports);
    } finally {
      await removeRunFolder(folder);
    }
  }

  private async runProcess(
    specification: ToolRunSpecification,
    runtime: ToolRuntime,
    prepared: PreparedRuntime,
    folder: RunFolder,
    stopSignal: AbortSignal,
    onProgress: ((progress: ToolRunProgress) => void) | null,
  ): Promise<ToolRunOutcome> {
    const { logger } = this.options;
    const startedAt = Date.now();
    const progressWatch = onProgress === null ? null : watchWorkProgress(folder.progressFile, this.options.progressCheckMilliseconds ?? defaultProgressCheckMilliseconds, (work) => { onProgress({ kind: "work", ...work }); });
    const exit = await runToolProcess(prepared.launch(folder, specification.limits, runAccess(folder, specification, this.localData)), {
      timeoutMilliseconds: specification.limits.timeoutMilliseconds,
      outputDirectory: folder.outputDirectory,
      maximumOutputBytes: specification.limits.maximumOutputBytes,
      outputCheckMilliseconds: this.options.outputCheckMilliseconds ?? defaultOutputCheckMilliseconds,
      stderrTailBytes: this.options.stderrLogBytes,
      failureMarkers: runtime.failureMarkers,
      stopSignal,
    }).finally(() => { progressWatch?.close(); });
    const outcome = await outcomeOf(exit, folder, specification.limits);
    logger.log("info", "tool_run_finished", {
      turn_id: specification.runId,
      tool_name: specification.tool.name,
      runtime: runtime.kind,
      sdk_version: specification.sdk.version,
      workspace_access: specification.workspace?.access ?? "none",
      workspace_files: Object.keys(specification.workspaceFiles).length,
      file_sets: Object.keys(specification.fileSets).length,
      outcome: outcome.kind,
      reason: outcome.kind === "failed" ? outcome.reason : null,
      exit_code: exit.exitCode,
      duration_milliseconds: Date.now() - startedAt,
      stdout_bytes: exit.stdoutBytes,
    });
    if (exit.stderrTail !== "") logger.log("debug", "tool_stderr", { turn_id: specification.runId, stderr_tail: exit.stderrTail });
    return outcome;
  }

  private async upload(
    specification: ToolRunSpecification,
    folder: RunFolder,
    outputs: Readonly<Record<string, JsonValue>>,
    uploader: ToolOutputUploader | null,
    stopSignal: AbortSignal,
  ): Promise<ToolRunOutcome> {
    if (Object.keys(specification.uploads).length === 0) return { kind: "completed", outputs };
    const uploaded = await uploadOutputFiles(folder, outputs, specification.uploads, uploader, stopSignal);
    if (uploaded.kind === "failed") {
      this.options.logger.log("warn", "tool_output_upload_failed", { turn_id: specification.runId, output: uploaded.output, detail: uploaded.detail, cause: uploaded.cause ?? null });
      return failed("upload_failed", 0, `Output '${uploaded.output}': ${uploaded.detail}`);
    }
    return { kind: "completed", outputs: uploaded.outputs };
  }
}

function failed(reason: Extract<ToolRunOutcome, { kind: "failed" }>["reason"], exitCode: number | null = null, detail?: string): Extract<ToolRunOutcome, { kind: "failed" }> {
  return detail === undefined ? { kind: "failed", reason, exitCode } : { kind: "failed", reason, exitCode, detail };
}

/**
 * A local data folder as configured and, if the PC owner linked it elsewhere (one model
 * folder for several connectors), where the link points: a tool may open it either way.
 */
function bothForms(folder: string): string[] {
  const resolved = fs.realpathSync.native(folder);
  return resolved === folder ? [folder] : [folder, resolved];
}

/**
 * The run folder to read, `out/` and `tmp/` to write, the PC's derived data to read and write, its
 * models to read, and the workspace only as far as granted (Q-81). Workspace files and file
 * sets are copies inside the run folder, so they need no grant.
 */
function runAccess(folder: RunFolder, specification: ToolRunSpecification, localData: ToolLocalData): RunAccess {
  const workspace = specification.workspace;
  const derivedData = bothForms(localData.derivedDataDirectory);
  const models = bothForms(localData.modelDirectory);
  return {
    readPaths: [folder.path, ...derivedData, ...models, ...(workspace === null ? [] : [workspace.path])],
    writePaths: [folder.outputDirectory, folder.temporaryDirectory, ...derivedData, ...(workspace?.access === "read_write" ? [workspace.path] : [])],
  };
}

/** Classifies how the process ended; the first applicable rule wins. */
async function outcomeOf(exit: ToolProcessExit, folder: RunFolder, limits: ToolRunLimits): Promise<ToolRunOutcome> {
  const folderTooLarge: ToolRunOutcome = { kind: "output_too_large", limit: "output_folder", maximumBytes: limits.maximumOutputBytes };
  if (exit.stoppedBy === "stop_signal") return { kind: "stopped" };
  if (exit.stoppedBy === "timeout") return { kind: "timed_out" };
  if (exit.stoppedBy === "output_limit") return folderTooLarge;
  if (!exit.started) return failed("start_failed");
  if (exit.exitCode !== 0) {
    const reason = exit.stderr.memoryExhausted ? "memory_exhausted" : exit.stderr.accessDenied ? "access_denied" : "exited_with_error";
    // A tool's refusal in its own words reaches the Run (E13); the rest of stderr stays in the log.
    return reason === "exited_with_error" && exit.stderr.refusal !== null ? failed(reason, exit.exitCode, exit.stderr.refusal) : failed(reason, exit.exitCode);
  }
  // Checked again at exit: the tool may have written the excess after the last check.
  if ((await directoryBytes(folder.outputDirectory)) > limits.maximumOutputBytes) return folderTooLarge;
  if (!fs.existsSync(folder.resultFile)) return failed("result_missing", 0);
  if (fs.statSync(folder.resultFile).size > limits.maximumResultBytes) {
    return { kind: "output_too_large", limit: "result_file", maximumBytes: limits.maximumResultBytes };
  }
  const reading = readToolResult(fs.readFileSync(folder.resultFile, "utf8"));
  if (reading.kind === "invalid") return failed("result_invalid", 0);
  return { kind: "completed", outputs: reading.outputs };
}

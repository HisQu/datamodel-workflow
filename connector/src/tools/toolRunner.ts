import fs from "node:fs";

import type { Logger } from "../logging/logger.js";
import { directoryBytes, prepareRunFolder, removeRunFolder, type RunFolder } from "./runFolder.js";
import { buildToolRequest, readToolResult } from "./toolIoFormat.js";
import { runToolProcess, type ToolProcessExit } from "./toolProcess.js";
import type { RunAccess, ToolRuntime } from "./toolRuntime.js";
import type { ToolRunLimits, ToolRunOutcome, ToolRunSpecification, ToolRuntimeIdentity, ToolRuntimeKind } from "./toolRunTypes.js";

export interface ToolRunnerOptions {
  readonly dataDirectory: string;
  /** The runtimes this PC offers; a run in any other is refused. */
  readonly runtimes: readonly ToolRuntime[];
  /** The end of stderr kept in the local log (`limits.maximum_tool_stderr_log_bytes`). */
  readonly stderrLogBytes: number;
  readonly logger: Logger;
  /** How often `out/` is measured while the tool runs. */
  readonly outputCheckMilliseconds?: number;
}

const defaultOutputCheckMilliseconds = 250;

/**
 * Runs reviewed tools on this PC (processes.md P-6, ADR-0015), whatever their runtime: a
 * new run folder with `request.json`, the runtime's confined process under the run's
 * limits, the result read from `out/result.json`, the folder deleted. It never throws for
 * a tool's failure.
 */
export class ToolRunner {
  private readonly runtimes: ReadonlyMap<ToolRuntimeKind, ToolRuntime>;

  constructor(private readonly options: ToolRunnerOptions) {
    this.runtimes = new Map(options.runtimes.map((runtime) => [runtime.kind, runtime]));
  }

  /** The runtime's identity, or `undefined` when this PC does not offer it. */
  identityOf(kind: ToolRuntimeKind): ToolRuntimeIdentity | undefined {
    return this.runtimes.get(kind)?.identity;
  }

  async run(specification: ToolRunSpecification, stopSignal: AbortSignal): Promise<ToolRunOutcome> {
    const runtime = this.runtimes.get(specification.runtime);
    if (runtime === undefined) return { kind: "failed", reason: "runtime_unavailable", exitCode: null };
    const { logger } = this.options;
    const folder = prepareRunFolder(this.options.dataDirectory, specification.runId, buildToolRequest(specification), {
      toolFileName: specification.tool.fileName,
      toolFileSuffix: runtime.toolFileSuffix,
      toolSource: specification.tool.source,
      supportFiles: runtime.supportFiles,
    });
    const startedAt = Date.now();
    try {
      const exit = await runToolProcess(runtime.launch(folder, specification.limits, runAccess(folder, specification)), {
        timeoutMilliseconds: specification.limits.timeoutMilliseconds,
        outputDirectory: folder.outputDirectory,
        maximumOutputBytes: specification.limits.maximumOutputBytes,
        outputCheckMilliseconds: this.options.outputCheckMilliseconds ?? defaultOutputCheckMilliseconds,
        stderrTailBytes: this.options.stderrLogBytes,
        failureMarkers: runtime.failureMarkers,
        stopSignal,
      });
      const outcome = await outcomeOf(exit, folder, specification.limits);
      logger.log("info", "tool_run_finished", {
        turn_id: specification.runId,
        tool_name: specification.tool.name,
        runtime: runtime.kind,
        workspace_access: specification.workspace?.access ?? "none",
        outcome: outcome.kind,
        reason: outcome.kind === "failed" ? outcome.reason : null,
        exit_code: exit.exitCode,
        duration_milliseconds: Date.now() - startedAt,
        stdout_bytes: exit.stdoutBytes,
      });
      if (exit.stderrTail !== "") logger.log("debug", "tool_stderr", { turn_id: specification.runId, stderr_tail: exit.stderrTail });
      return outcome;
    } finally {
      removeRunFolder(folder);
    }
  }
}

/** The run folder to read, `out/` to write, and the workspace only as far as granted (Q-81). */
function runAccess(folder: RunFolder, specification: ToolRunSpecification): RunAccess {
  const workspace = specification.workspace;
  return {
    readPaths: workspace === null ? [folder.path] : [folder.path, workspace.path],
    writePaths: workspace?.access === "read_write" ? [folder.outputDirectory, workspace.path] : [folder.outputDirectory],
  };
}

/** Classifies how the process ended; the first applicable rule wins. */
async function outcomeOf(exit: ToolProcessExit, folder: RunFolder, limits: ToolRunLimits): Promise<ToolRunOutcome> {
  const folderTooLarge: ToolRunOutcome = { kind: "output_too_large", limit: "output_folder", maximumBytes: limits.maximumOutputBytes };
  if (exit.stoppedBy === "stop_signal") return { kind: "stopped" };
  if (exit.stoppedBy === "timeout") return { kind: "timed_out" };
  if (exit.stoppedBy === "output_limit") return folderTooLarge;
  if (!exit.started) return { kind: "failed", reason: "start_failed", exitCode: null };
  if (exit.exitCode !== 0) {
    const reason = exit.stderr.memoryExhausted ? "memory_exhausted" : exit.stderr.accessDenied ? "access_denied" : "exited_with_error";
    return { kind: "failed", reason, exitCode: exit.exitCode };
  }
  // Checked again at exit: the tool may have written the excess after the last check.
  if ((await directoryBytes(folder.outputDirectory)) > limits.maximumOutputBytes) return folderTooLarge;
  if (!fs.existsSync(folder.resultFile)) return { kind: "failed", reason: "result_missing", exitCode: 0 };
  if (fs.statSync(folder.resultFile).size > limits.maximumResultBytes) {
    return { kind: "output_too_large", limit: "result_file", maximumBytes: limits.maximumResultBytes };
  }
  const reading = readToolResult(fs.readFileSync(folder.resultFile, "utf8"));
  if (reading.kind === "invalid") return { kind: "failed", reason: "result_invalid", exitCode: 0 };
  return { kind: "completed", outputs: reading.outputs };
}

import { killProcessTree, spawnProcessTree, type PipedChildProcess, type ProcessLaunch } from "../childProcess/processTree.js";
import { directoryBytes } from "./runFolder.js";
import { StderrWatch, type StderrFindings } from "./stderrWatch.js";
import type { FailureMarkers } from "./toolRuntime.js";

/** Why the connector ended a tool process before it exited by itself. */
export type ToolProcessStop = "timeout" | "output_limit" | "stop_signal";

export interface ToolProcessSupervision {
  readonly timeoutMilliseconds: number;
  readonly outputDirectory: string;
  readonly maximumOutputBytes: number;
  readonly outputCheckMilliseconds: number;
  readonly stderrTailBytes: number;
  readonly failureMarkers: FailureMarkers;
  readonly stopSignal: AbortSignal;
}

export interface ToolProcessExit {
  /** `false` when the process could not be started at all. */
  readonly started: boolean;
  readonly exitCode: number | null;
  readonly signal: NodeJS.Signals | null;
  /** The first reason the connector killed it, or `null` if it exited by itself. */
  readonly stoppedBy: ToolProcessStop | null;
  readonly stderr: StderrFindings;
  readonly stderrTail: string;
  readonly stdoutBytes: number;
}

/**
 * Runs one tool process, of any runtime, to its end under the run's limits (processes.md
 * P-6): wall time, output size under `out/` (checked while it runs, so a runaway tool
 * cannot fill the disk) and the caller's stop signal each kill the whole process tree
 * (`taskkill /T` on Windows). Its stdin stays open: every SDK ends the tool when the pipe
 * closes, which is how a tool notices that the connector died (CN-12).
 */
export async function runToolProcess(launch: ProcessLaunch, supervision: ToolProcessSupervision): Promise<ToolProcessExit> {
  const stderr = new StderrWatch(supervision.failureMarkers, supervision.stderrTailBytes);
  let stdoutBytes = 0;
  let stoppedBy: ToolProcessStop | null = null;
  let child: PipedChildProcess;
  try {
    child = spawnProcessTree(launch);
  } catch {
    return { started: false, exitCode: null, signal: null, stoppedBy: null, stderr: stderr.findingsAt(null), stderrTail: "", stdoutBytes: 0 };
  }

  const stop = (reason: ToolProcessStop): void => {
    if (stoppedBy !== null) return;
    stoppedBy = reason;
    void killProcessTree(child);
  };
  const ended = new Promise<{ started: boolean; exitCode: number | null; signal: NodeJS.Signals | null }>((resolve) => {
    child.once("error", () => {
      if (child.pid === undefined) resolve({ started: false, exitCode: null, signal: null });
    });
    child.once("close", (exitCode, signal) => {
      resolve({ started: true, exitCode, signal });
    });
  });
  child.stdin.on("error", () => undefined);
  child.stdout.on("data", (chunk: Buffer) => { stdoutBytes += chunk.length; });
  child.stderr.on("data", (chunk: Buffer) => { stderr.add(chunk); });

  const onStop = (): void => { stop("stop_signal"); };
  if (supervision.stopSignal.aborted) onStop();
  supervision.stopSignal.addEventListener("abort", onStop, { once: true });
  const timer = setTimeout(() => { stop("timeout"); }, supervision.timeoutMilliseconds);
  const outputWatch = watchOutputSize(supervision, () => { stop("output_limit"); });

  try {
    const exit = await ended;
    return { ...exit, stoppedBy, stderr: stderr.findingsAt(exit.exitCode), stderrTail: stderr.tailText, stdoutBytes };
  } finally {
    clearTimeout(timer);
    outputWatch.close();
    supervision.stopSignal.removeEventListener("abort", onStop);
    child.stdin.destroy();
  }
}

function watchOutputSize(supervision: ToolProcessSupervision, exceeded: () => void): { close(): void } {
  let checking = false;
  const interval = setInterval(() => {
    if (checking) return;
    checking = true;
    directoryBytes(supervision.outputDirectory)
      .then((bytes) => { if (bytes > supervision.maximumOutputBytes) exceeded(); })
      .catch(() => undefined)
      .finally(() => { checking = false; });
  }, supervision.outputCheckMilliseconds);
  return { close: () => { clearInterval(interval); } };
}

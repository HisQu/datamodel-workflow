import { killProcessTree, spawnProcessTree, type ProcessLaunch } from "./processTree.js";

export interface OutputLimits {
  readonly timeoutMilliseconds: number;
  readonly maximumBytes: number;
}

/** How a short read-only command ended: what it printed, or why it gave nothing usable. */
export type BoundedRun =
  | { readonly kind: "printed"; readonly output: string }
  | { readonly kind: "not_started" }
  | { readonly kind: "timed_out" }
  | { readonly kind: "too_large" }
  | { readonly kind: "exited"; readonly exitCode: number | null };

/**
 * Runs a short read-only command and returns what it printed, or `null` when it failed,
 * ran past its time or printed more than allowed (`boundedRun` says which).
 */
export async function boundedOutput(launch: ProcessLaunch, limits: OutputLimits): Promise<string | null> {
  const run = await boundedRun(launch, limits);
  return run.kind === "printed" ? run.output : null;
}

/**
 * Runs a short read-only command; one that runs past its time or prints more than allowed has
 * its process tree ended. Its input is closed at once and what it writes to stderr is not kept.
 */
export async function boundedRun(launch: ProcessLaunch, limits: OutputLimits): Promise<BoundedRun> {
  let child: ReturnType<typeof spawnProcessTree>;
  try {
    child = spawnProcessTree(launch);
  } catch {
    return { kind: "not_started" };
  }
  const chunks: Buffer[] = [];
  // Changed from callbacks, so kept in an object the compiler does not narrow.
  const reading: { length: number; stopped: "timed_out" | "too_large" | null } = { length: 0, stopped: null };
  const stop = (why: "timed_out" | "too_large"): void => {
    if (reading.stopped !== null) return;
    reading.stopped = why;
    void killProcessTree(child);
  };
  // `close` comes after the last output, unlike `exit`; `error` alone when it never started.
  const ended = new Promise<{ readonly started: boolean; readonly exitCode: number | null }>((resolve) => {
    child.once("close", (exitCode: number | null) => { resolve({ started: true, exitCode }); });
    child.once("error", () => { resolve({ started: false, exitCode: null }); });
  });
  child.stdin.end();
  child.stderr.resume();
  child.stdout.on("data", (chunk: Buffer) => {
    if (reading.stopped !== null) return;
    reading.length += chunk.length;
    if (reading.length > limits.maximumBytes) stop("too_large");
    else chunks.push(chunk);
  });
  const timer = setTimeout(() => { stop("timed_out"); }, limits.timeoutMilliseconds);
  try {
    const { started, exitCode } = await ended;
    if (!started) return { kind: "not_started" };
    if (reading.stopped !== null) return { kind: reading.stopped };
    return exitCode === 0 ? { kind: "printed", output: Buffer.concat(chunks).toString("utf8") } : { kind: "exited", exitCode };
  } finally {
    clearTimeout(timer);
  }
}

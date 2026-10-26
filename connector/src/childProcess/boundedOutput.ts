import { killProcessTree, spawnProcessTree, type ProcessLaunch } from "./processTree.js";

export interface OutputLimits {
  readonly timeoutMilliseconds: number;
  readonly maximumBytes: number;
}

/**
 * Runs a short read-only command and returns what it printed, or `null` when it failed,
 * ran past its time or printed more than allowed: then its process tree is ended. Its
 * input is closed at once and what it writes to stderr is not kept.
 */
export async function boundedOutput(launch: ProcessLaunch, limits: OutputLimits): Promise<string | null> {
  let child: ReturnType<typeof spawnProcessTree>;
  try {
    child = spawnProcessTree(launch);
  } catch {
    return null;
  }
  const chunks: Buffer[] = [];
  // Changed from callbacks, so kept in an object the compiler does not narrow.
  const reading = { length: 0, withinLimits: true };
  const stop = (): void => {
    if (!reading.withinLimits) return;
    reading.withinLimits = false;
    void killProcessTree(child);
  };
  // `close` comes after the last output, unlike `exit`; `error` alone when it never started.
  const ended = new Promise<number | null>((resolve) => {
    child.once("close", (exitCode: number | null) => { resolve(exitCode); });
    child.once("error", () => { resolve(null); });
  });
  child.stdin.end();
  child.stderr.resume();
  child.stdout.on("data", (chunk: Buffer) => {
    if (!reading.withinLimits) return;
    reading.length += chunk.length;
    if (reading.length > limits.maximumBytes) stop();
    else chunks.push(chunk);
  });
  const timer = setTimeout(stop, limits.timeoutMilliseconds);
  try {
    const exitCode = await ended;
    return reading.withinLimits && exitCode === 0 ? Buffer.concat(chunks).toString("utf8") : null;
  } finally {
    clearTimeout(timer);
  }
}

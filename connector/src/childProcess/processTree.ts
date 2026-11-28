import { spawn, type ChildProcess, type ChildProcessByStdio } from "node:child_process";
import type { Readable, Writable } from "node:stream";

export type PipedChildProcess = ChildProcessByStdio<Writable, Readable, Readable>;

export interface ProcessLaunch {
  readonly command: string;
  readonly args: readonly string[];
  readonly cwd: string;
  readonly environment: NodeJS.ProcessEnv;
  /** Windows only: pass `args` to the program as written, for a `cmd.exe /c` line already quoted. */
  readonly windowsVerbatimArguments?: boolean;
}

/**
 * Starts a child with piped stdio. Elsewhere than Windows it leads its own process group,
 * so the whole tree can be signalled at once. On every platform its stdin is the
 * connector's pipe: when the connector dies the pipe closes, and ACP adapters exit on
 * end of input (CN-12, "children are started so that they do").
 */
export function spawnProcessTree(launch: ProcessLaunch): PipedChildProcess {
  // A probe that goes on after the end would start an adapter the last sweep never saw.
  if (ending) throw new ConnectorEndingError();
  const child = spawn(launch.command, [...launch.args], {
    cwd: launch.cwd,
    env: launch.environment,
    stdio: ["pipe", "pipe", "pipe"],
    detached: process.platform !== "win32",
    windowsHide: true,
    windowsVerbatimArguments: launch.windowsVerbatimArguments === true,
  });
  liveTrees.add(child);
  const forget = (): void => { liveTrees.delete(child); };
  child.once("exit", forget);
  child.once("error", forget);
  return child;
}

/** Every child `spawnProcessTree` started that has not exited: the adapters, tools, GTA and logins of this connector. */
const liveTrees = new Set<ChildProcess>();
/** Set by the end's last sweep: from then on no program starts. */
let ending = false;

/** The connector is ending: it starts no program any more. */
export class ConnectorEndingError extends Error {
  constructor() {
    super("The connector is ending: it starts no program.");
  }
}

/**
 * Whether programs may start: `false` from the end's last sweep on, `true` when a run starts
 * (one per process; again only in tests).
 */
export function allowProcessTrees(allowed: boolean): void {
  ending = !allowed;
}

/** How many programs the connector started still run. */
export function liveProcessTreeCount(): number {
  return liveTrees.size;
}

/**
 * The connector's last step (E1): kills every program it started that still runs, each with
 * its tree, and waits for them at most `withinMilliseconds`. Resolves with how many still run.
 */
export async function killEveryProcessTree(withinMilliseconds: number): Promise<number> {
  ending = true;
  const killed = Promise.all([...liveTrees].map((child) => killProcessTree(child)));
  await new Promise<void>((resolve) => {
    const timer = setTimeout(resolve, withinMilliseconds);
    void killed.then(() => { clearTimeout(timer); resolve(); });
  });
  return liveTrees.size;
}

export function hasExited(child: { readonly exitCode: number | null; readonly signalCode: NodeJS.Signals | null }): boolean {
  return child.exitCode !== null || child.signalCode !== null;
}

/** Resolves once the child has exited (immediately if it already has). */
export function waitForExit(child: ChildProcess): Promise<void> {
  if (hasExited(child)) return Promise.resolve();
  return new Promise((resolve) => child.once("exit", () => { resolve(); }));
}

/**
 * Kills a child and every process it started (CN-11): `taskkill /T /F` on Windows, the
 * process group elsewhere (or the child alone where it leads no group, such as a login that
 * shares the terminal). Resolves when the child itself has exited.
 */
export async function killProcessTree(child: ChildProcess): Promise<void> {
  const processId = child.pid;
  if (processId === undefined || hasExited(child)) return;
  const exited = waitForExit(child);
  if (process.platform === "win32") {
    await runTaskkill(processId);
  } else {
    try {
      process.kill(-processId, "SIGKILL");
    } catch {
      child.kill("SIGKILL");
    }
  }
  await exited;
}

function runTaskkill(processId: number): Promise<void> {
  return new Promise((resolve) => {
    const taskkill = spawn("taskkill", ["/PID", String(processId), "/T", "/F"], { stdio: "ignore", windowsHide: true });
    taskkill.once("exit", () => { resolve(); });
    taskkill.once("error", () => { resolve(); });
  });
}

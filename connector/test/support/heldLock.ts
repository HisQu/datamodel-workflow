import { spawn } from "node:child_process";

/** Another process holding an `ExclusiveLock` (src/storage/exclusiveLock.ts), as a second connector or `tools` command would. */
export interface HeldLock {
  /** The holder's process ID. */
  readonly processId: number;
  /** Resolves when the holder has ended. */
  readonly ended: Promise<void>;
  /** Ends the holder without releasing: its lock goes with it. */
  kill(): Promise<void>;
}

/**
 * Holds the lock on `file` in a new process until it is killed or, with `release`, runs
 * `release.script` (with `fs` at hand) that many milliseconds after taking it, then releases
 * it and ends. The holder releases by itself, since a process waiting for the lock waits
 * synchronously.
 */
export async function holdLock(file: string, release?: { readonly afterMilliseconds: number; readonly script: string }): Promise<HeldLock> {
  const holder = spawn(process.execPath, ["-e", `
    const fs = require("node:fs");
    const lock = new (require("node:sqlite").DatabaseSync)(${JSON.stringify(file)}, { timeout: 0 });
    lock.exec("BEGIN EXCLUSIVE");
    console.log("held");
    ${release === undefined ? "setInterval(() => {}, 60_000);" : `setTimeout(() => { ${release.script}; lock.exec("ROLLBACK"); process.exit(0); }, ${String(release.afterMilliseconds)});`}
  `]);
  const ended = new Promise<void>((resolve) => { holder.once("exit", () => { resolve(); }); });
  await Promise.race([
    new Promise<void>((resolve) => { holder.stdout.once("data", () => { resolve(); }); }),
    ended.then(() => { throw new Error("The lock holder ended before it held the lock."); }),
  ]);
  if (holder.pid === undefined) throw new Error("The lock holder has no process ID.");
  return {
    processId: holder.pid,
    ended,
    kill: () => {
      holder.kill("SIGKILL");
      return ended;
    },
  };
}

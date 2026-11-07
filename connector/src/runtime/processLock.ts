import fs from "node:fs";
import path from "node:path";

import { ExclusiveLock, LockBusyError } from "../storage/exclusiveLock.js";

export class ConnectorAlreadyRunningError extends Error {
  /** `null` only in the moment between the holder taking the lock and writing its process ID. */
  constructor(readonly processId: number | null) {
    super(processId === null
      ? "Another connector process is already running for this server."
      : `Another connector process (${processId}) is already running for this server.`);
  }
}

/** How long a start waits for the lock, so a `status` or `forget` looking at it at that moment doesn't fail the start. */
const acquireWaitMilliseconds = 2000;

/** How long `holder` waits for a holder that has just taken the lock to write its process ID. */
const processIdWaitMilliseconds = 2000;

/**
 * The files of a server directory's process lock: `lock`, which the operating system releases
 * when its holder ends (`storage/exclusiveLock.ts`), and `processId`, which the holder writes
 * once it holds the lock, only to name it. Both are the connector's own (P5's erasure lists them).
 */
export interface ProcessLockFiles {
  readonly lock: string;
  readonly processId: string;
}

/**
 * Keeps a second connector process for the same server off this PC (connector-protocol.md
 * "Authentication" 5): two processes would share one identity and replace each other. The lock
 * goes with its holder however it ends, so no leftover file and no process ID reused after a
 * restart ever reads as a running connector. A connector of a version before this lock, which
 * held only the process ID file, is not seen (connector.md, as built: the process lock).
 */
export class ProcessLock {
  private constructor(private readonly lock: ExclusiveLock) {}

  static filesOf(directory: string): ProcessLockFiles {
    return { lock: path.join(directory, "connector-lock.sqlite"), processId: path.join(directory, "connector.lock") };
  }

  static acquire(directory: string): ProcessLock {
    fs.mkdirSync(directory, { recursive: true });
    const files = ProcessLock.filesOf(directory);
    let lock: ExclusiveLock;
    try {
      lock = ExclusiveLock.acquire(files.lock, acquireWaitMilliseconds);
    } catch (error) {
      if (error instanceof LockBusyError) throw new ConnectorAlreadyRunningError(writtenProcessId(files.processId));
      throw error;
    }
    try {
      fs.writeFileSync(files.processId, String(process.pid));
    } catch (error) {
      lock.release();
      throw error;
    }
    return new ProcessLock(lock);
  }

  /**
   * The process holding the lock, by the ID it wrote; `null` when nobody holds it. Looking
   * takes the lock for a moment, without waiting, when it is free.
   */
  static holder(directory: string): number | null {
    const files = ProcessLock.filesOf(directory);
    if (!fs.existsSync(files.lock)) return null;
    const until = Date.now() + processIdWaitMilliseconds;
    for (;;) {
      if (!isHeld(files.lock)) return null;
      const processId = writtenProcessId(files.processId);
      if (processId !== null) return processId;
      if (Date.now() >= until) throw new Error(`The connector lock in ${directory} is held by a process that wrote no process ID.`);
      Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, 20);
    }
  }

  release(): void {
    this.lock.release();
  }
}

function isHeld(lockFile: string): boolean {
  try {
    ExclusiveLock.acquire(lockFile, 0).release();
    return false;
  } catch (error) {
    if (error instanceof LockBusyError) return true;
    throw error;
  }
}

function writtenProcessId(processIdFile: string): number | null {
  let text: string;
  try {
    text = fs.readFileSync(processIdFile, "utf8");
  } catch {
    return null;
  }
  const processId = Number.parseInt(text, 10);
  return Number.isInteger(processId) && processId > 0 ? processId : null;
}

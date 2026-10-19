import fs from "node:fs";
import path from "node:path";

export class ConnectorAlreadyRunningError extends Error {
  constructor(readonly processId: number) {
    super(`Another connector process (${processId}) is already running for this server.`);
  }
}

/**
 * Keeps a second connector process for the same server off this PC (connector-protocol.md
 * "Authentication" 5): two processes would share one identity and replace each other.
 */
export class ProcessLock {
  private constructor(private readonly lockPath: string) {}

  static acquire(directory: string): ProcessLock {
    fs.mkdirSync(directory, { recursive: true });
    const lockPath = path.join(directory, "connector.lock");
    for (let attempt = 0; attempt < 2; attempt += 1) {
      try {
        fs.writeFileSync(lockPath, String(process.pid), { flag: "wx" });
        return new ProcessLock(lockPath);
      } catch (error) {
        if ((error as NodeJS.ErrnoException).code !== "EEXIST") throw error;
        const holder = ProcessLock.holder(directory);
        if (holder !== null) throw new ConnectorAlreadyRunningError(holder);
        fs.rmSync(lockPath, { force: true });
      }
    }
    throw new Error("Could not take the connector lock.");
  }

  /** The process holding the lock, if it is still alive. */
  static holder(directory: string): number | null {
    const lockPath = path.join(directory, "connector.lock");
    if (!fs.existsSync(lockPath)) return null;
    const processId = Number.parseInt(fs.readFileSync(lockPath, "utf8"), 10);
    if (!Number.isInteger(processId) || processId <= 0) return null;
    try {
      process.kill(processId, 0);
      return processId;
    } catch {
      return null;
    }
  }

  release(): void {
    fs.rmSync(this.lockPath, { force: true });
  }
}

import fs from "node:fs";
import path from "node:path";

/**
 * Waits out Windows' short locks: a process tree that was just killed can hold its working
 * folder for a second or two, until its last process is gone. Linear backoff, about 3.6 s.
 */
const removalRetries = { maxRetries: 8, retryDelay: 100 } as const;

/**
 * Removes a folder the connector made and resolves whether it is gone; never rejects.
 * Asynchronous on purpose: Node 24's `rmSync` throws `EPERM` at once on Windows and
 * ignores `maxRetries` (F-1), while `fs.promises.rm` retries. A folder still held is
 * left for `removeLeftoverFolders` at the next probe or start.
 */
export async function removeFolder(folder: string): Promise<boolean> {
  try {
    await fs.promises.rm(folder, { recursive: true, force: true, ...removalRetries });
    return true;
  } catch {
    return false;
  }
}

/**
 * Removes every entry of `parent` except those in `inUse`, one by one, so one held folder
 * does not keep the others. Never throws; returns the names it could not remove.
 */
export function removeLeftoverFolders(parent: string, inUse: ReadonlySet<string> = new Set()): string[] {
  let names: string[];
  try {
    names = fs.readdirSync(parent);
  } catch {
    return [];
  }
  return names.filter((name) => {
    const entry = path.join(parent, name);
    if (inUse.has(entry)) return false;
    try {
      fs.rmSync(entry, { recursive: true, force: true });
      return false;
    } catch {
      return true;
    }
  });
}

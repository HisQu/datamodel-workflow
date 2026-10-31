import { DatabaseSync } from "node:sqlite";

/** Another process held the lock for the whole wait. */
export class LockBusyError extends Error {}

/** SQLite's result code for a database another connection has locked. */
const sqliteBusy = 5;

/**
 * An exclusive lock between processes on this PC that the operating system releases when its
 * holder ends, however it ends: SQLite's `EXCLUSIVE` transaction on the lock file, through
 * Node's built-in `node:sqlite`, which takes the system's file lock (`fcntl`, `LockFileEx`).
 * Nothing is stored in the file. A holder keeps the lock for as long as it lives, paused or
 * not, and nobody but the holder or the system releases it, so no age or process ID is ever
 * guessed (C3-11).
 */
export class ExclusiveLock {
  private constructor(private readonly database: DatabaseSync) {}

  /** Takes the lock, waiting up to `waitMilliseconds` while another process holds it. */
  static acquire(file: string, waitMilliseconds: number): ExclusiveLock {
    const database = new DatabaseSync(file, { timeout: waitMilliseconds });
    try {
      database.exec("BEGIN EXCLUSIVE");
      return new ExclusiveLock(database);
    } catch (error) {
      database.close();
      if ((error as { errcode?: unknown }).errcode === sqliteBusy) throw new LockBusyError(`The lock ${file} stayed taken.`, { cause: error });
      throw error;
    }
  }

  release(): void {
    this.database.exec("ROLLBACK");
    this.database.close();
  }
}

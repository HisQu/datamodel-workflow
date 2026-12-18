import { spawnSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";

/**
 * The file name of the program process `processId` runs: `null` when no process has that ID,
 * `undefined` when the system could not say. A record that keeps only a process ID needs this,
 * since Windows soon gives a dead process's ID to another program.
 */
export function processProgramName(processId: number): string | null | undefined {
  if (process.platform === "win32") {
    const listed = spawnSync("tasklist", ["/FI", `PID eq ${processId}`, "/FO", "CSV", "/NH"], { encoding: "utf8", windowsHide: true, timeout: 10_000 });
    if (listed.error !== undefined || listed.status !== 0) return undefined;
    // `"dmw-connector.exe","1234",…`; with no such process, a localized note and no quote.
    const row = /^"([^"]+)","(\d+)"/m.exec(listed.stdout);
    return row?.[1] !== undefined && Number(row[2]) === processId ? row[1] : null;
  }
  if (process.platform === "linux") {
    // The executable itself: `ps`'s name is the process's title, which a program may change.
    try {
      return path.basename(fs.readlinkSync(`/proc/${processId}/exe`).replace(/ \(deleted\)$/, ""));
    } catch (error) {
      return (error as NodeJS.ErrnoException).code === "ENOENT" ? null : undefined;
    }
  }
  const listed = spawnSync("ps", ["-p", String(processId), "-o", "comm="], { encoding: "utf8", timeout: 10_000 });
  if (listed.error !== undefined || listed.status === null) return undefined;
  const program = listed.stdout.trim();
  return listed.status === 0 && program !== "" ? path.basename(program) : null;
}

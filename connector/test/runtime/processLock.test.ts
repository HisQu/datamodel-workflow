import { spawn } from "node:child_process";
import fs from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

import { ConnectorAlreadyRunningError, ProcessLock } from "../../src/runtime/processLock.js";
import { temporaryDirectory } from "../support/fixtures.js";
import { holdLock } from "../support/heldLock.js";

describe("one connector process per server (connector-protocol.md \"Authentication\" 5)", () => {
  // Spec (lead, 7 Nov, from P7's finding at processLock.ts:20-46): a lock left by a connector
  // that ended, whose process ID now belongs to another live process (after a restart), is no
  // running connector: it blocks neither `run` nor `forget` nor `pair`.
  it("starts over a leftover connector.lock whose process ID is alive but holds nothing", () => {
    const directory = temporaryDirectory("process-lock-leftover");
    const unrelated = spawn(process.execPath, ["-e", "setInterval(() => {}, 60000)"], { stdio: "ignore" });
    try {
      // What a connector that crashed leaves behind, with an ID the system gave out again.
      fs.writeFileSync(path.join(directory, "connector.lock"), String(unrelated.pid));
      expect(ProcessLock.holder(directory)).toBeNull();
      const lock = ProcessLock.acquire(directory);
      expect(ProcessLock.holder(directory)).toBe(process.pid);
      lock.release();
      expect(ProcessLock.holder(directory)).toBeNull();
    } finally {
      unrelated.kill();
    }
  });

  // Spec (connector-protocol.md "Authentication" 5; lead, 7 Nov: keep the busy result): while
  // another process holds the lock, a start is refused with that process's ID; once it is
  // killed, without releasing anything, the next start goes ahead.
  it("refuses a start while another process holds the lock, and frees it when that process is killed", async () => {
    const directory = temporaryDirectory("process-lock-held");
    const files = ProcessLock.filesOf(directory);
    const other = await holdLock(files.lock);
    try {
      fs.writeFileSync(files.processId, String(other.processId));
      expect(refusalOf(() => ProcessLock.acquire(directory)).processId).toBe(other.processId);
      expect(ProcessLock.holder(directory)).toBe(other.processId);
    } finally {
      await other.kill();
    }
    expect(ProcessLock.holder(directory)).toBeNull();
    ProcessLock.acquire(directory).release();
  });
});

function refusalOf(start: () => unknown): ConnectorAlreadyRunningError {
  try {
    start();
  } catch (error) {
    if (error instanceof ConnectorAlreadyRunningError) return error;
    throw error;
  }
  throw new Error("The start was not refused.");
}
